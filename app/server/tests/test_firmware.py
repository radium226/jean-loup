import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Timer
from unittest.mock import patch

import pytest
from click.testing import CliRunner
from conftest import StartService, wait_until
from fakes.pisugar import create_fake_pisugar
from test_controller import FakeSystem, Machine

from radium226.jean_loup.app.command import cli
from radium226.jean_loup.app.controller import controller as controller_module
from radium226.jean_loup.app.controller.clients import ServiceFailedError
from radium226.jean_loup.app.controller.controller import Controller, FirmwareUpdateRefusedError
from radium226.jean_loup.app.controller.events import EventKind, Source
from radium226.jean_loup.app.pisugar import firmware
from radium226.jean_loup.app.pisugar.pisugar3 import BOOTLOADER_MODE, PLUGGED_IN, Register

FAKE_PROGRAMS_FOLDER_PATH = Path(__file__).parent / "fakes/bin"


@pytest.fixture
def firmware_folder_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Put the fake program and a fake firmware where the service looks for them."""
    folder_path = tmp_path / "firmware"
    folder_path.mkdir()
    (folder_path / "version").write_text("1.4.5\n")
    monkeypatch.setenv("JEAN_LOUP_FIRMWARE_FOLDER", str(folder_path))
    monkeypatch.setenv("JEAN_LOUP_FAKE_PISUGAR", str(tmp_path / "state/registers.json"))
    monkeypatch.setenv("PATH", f"{FAKE_PROGRAMS_FOLDER_PATH}:{os.environ['PATH']}")
    return folder_path


@pytest.fixture
def machine(tmp_path: Path, firmware_folder_path: Path, start_service: StartService) -> Machine:  # noqa: ARG001
    return Machine(tmp_path, start_service)


def update(controller: Controller) -> None:
    with patch.object(controller_module, "_run_in_background", lambda function: function()):
        controller.update_firmware(Source.COMMAND)


def is_refused(controller: Controller) -> str | None:
    try:
        with patch.object(controller, "install_firmware"):
            update(controller)
    except FirmwareUpdateRefusedError as error:
        return str(error)
    return None


def test_the_firmware_is_updated(machine: Machine) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    alarm_at = now + timedelta(hours=3)
    machine.plan(next_picture_at=alarm_at, alarm_at=alarm_at)
    controller = machine.boot()
    installed_firmware = controller.get_firmware()
    assert (installed_firmware.installed_version, installed_firmware.available_version) == ("1.3.4", "1.4.5")

    update(controller)
    assert controller.get_firmware().installed_version == "1.4.5"
    assert controller.firmware_failure is None
    assert controller.events.list_latest(1)[0].kind is EventKind.FIRMWARE_UPDATED
    # The PiSugar had forgotten it
    assert machine.pisugar.read_alarm() == alarm_at.time()
    assert not controller.is_updating_firmware
    arguments = (machine.state_folder_path / "programmer-arguments").read_text()
    assert arguments.startswith("-b 1 -r ")
    assert arguments.endswith("/pisugar-3-ota.zip")


def test_when_the_update_is_refused(machine: Machine, firmware_folder_path: Path) -> None:
    controller = machine.boot()
    device = machine.pisugar.device
    assert is_refused(controller) is None
    controller.is_updating_firmware = False

    with patch.object(FakeSystem, "is_booting", return_value=True):
        assert is_refused(controller) == "booting"
    controller.is_updating_firmware = True
    assert is_refused(controller) == "already_updating"
    controller.is_updating_firmware = False
    controller.is_powering_off = True
    assert is_refused(controller) == "powering_off"
    controller.is_powering_off = False

    for version, expected in (("1.3.4", "already_installed"), ("1.3.3", "already_installed"), ("1.10.0", None)):
        (firmware_folder_path / "version").write_text(version)
        assert is_refused(controller) == expected
        controller.is_updating_firmware = False
    (firmware_folder_path / "version").unlink()
    assert is_refused(controller) == "not_available"
    (firmware_folder_path / "version").write_text("1.4.5")

    with machine.pisugar._write_allowed():  # noqa: SLF001
        device.write(Register.CONTROL, 0)
    assert is_refused(controller) == "not_plugged_in"
    with machine.pisugar._write_allowed():  # noqa: SLF001
        device.write(Register.CONTROL, PLUGGED_IN)
        device.write(Register.BATTERY_PERCENTAGE, 49)
    assert is_refused(controller) == "battery_too_low"


def test_an_interrupted_update_can_be_done_again(machine: Machine) -> None:
    controller = machine.boot()
    with machine.pisugar._write_allowed():  # noqa: SLF001
        machine.pisugar.device.write(Register.MODE, BOOTLOADER_MODE)
        machine.pisugar.device.write(Register.CONTROL, 0)
    assert controller.get_firmware().installed_version is None
    assert is_refused(controller) is None


def test_the_update_fails(machine: Machine) -> None:
    (machine.state_folder_path / "programmer").write_text("broken")
    controller = machine.boot()
    update(controller)
    assert controller.firmware_failure is not None
    assert "Flash write error" in controller.firmware_failure
    assert controller.events.list_latest(1)[0].kind is EventKind.FIRMWARE_FAILED
    assert controller.get_firmware().installed_version == "1.3.4"
    assert not controller.is_updating_firmware


def test_the_program_is_only_stopped_before_it_writes(
    tmp_path: Path, firmware_folder_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "state").mkdir()
    create_fake_pisugar(tmp_path / "state")
    monkeypatch.setattr(firmware, "FOLDER_PATH", firmware_folder_path)
    monkeypatch.setattr(firmware, "RESTART_TIMEOUT", 0.5)
    behaviour_file_path = tmp_path / "state/programmer"
    behaviour_file_path.write_text("stuck")
    with pytest.raises(firmware.FirmwareError, match="nothing has been written"):
        firmware.install_firmware(lambda _: None)

    # It's slower than the timeout, and waits again. But it has started to write
    behaviour_file_path.write_text("slow")
    progresses: list[int] = []
    Timer(1.5, behaviour_file_path.unlink).start()
    firmware.install_firmware(progresses.append)
    assert progresses == [25, 50, 75, 100]


def test_nothing_else_happens_during_the_update(tmp_path: Path, machine: Machine, start_service: StartService) -> None:
    behaviour_file_path = machine.state_folder_path / "programmer"
    behaviour_file_path.write_text("slow")
    controller = machine.boot()
    machine.plan(next_picture_at=datetime.now(UTC), alarm_at=None)
    controller.update_firmware(Source.COMMAND)
    wait_until(lambda: controller.get_firmware().update_progress == 25)
    controller.do_what_is_due()
    assert controller.pictures.list_all() == []
    with pytest.raises(ServiceFailedError, match="being updated"):
        controller.power_off(Source.WEBSITE)
    assert controller.get_status().battery_percentage is None
    behaviour_file_path.unlink()
    wait_until(lambda: not controller.is_updating_firmware)

    # With the command, which follows the progress
    start_service("Controller", "jean-loup-controller", JEAN_LOUP_DATA_FOLDER=tmp_path)
    assert "Installed: 1.4.5" in CliRunner().invoke(cli, ["pisugar-firmware"]).output
    (Path(os.environ["JEAN_LOUP_FIRMWARE_FOLDER"]) / "version").write_text("1.4.6")
    # There is no systemd in the tests, so nobody knows whether the boot is finished
    result = CliRunner().invoke(cli, ["update-pisugar-firmware", "--yes"])
    assert result.exit_code == 1
    assert "No such file" in result.output
