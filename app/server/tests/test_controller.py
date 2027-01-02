import json
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
import varlink
from conftest import FAKE_SERVICES, StartService, wait_until
from fakes.pisugar import create_fake_pisugar
from fakes.wifi_client import CHANNEL
from fakes.wifi_hotspot import DEVICES
from test_pisugar import press_button, press_power_button

from radium226.jean_loup.app.common.dates import format_date
from radium226.jean_loup.app.common.varlink import connect, error_name
from radium226.jean_loup.app.controller import controller as controller_module
from radium226.jean_loup.app.controller.clients import (
    Camera,
    PiSugar,
    PiSugarStatus,
    ServiceFailedError,
    System,
    Upgrade,
    WifiClient,
    WifiHotspot,
)
from radium226.jean_loup.app.controller.controller import Controller, Services
from radium226.jean_loup.app.controller.pictures import Intent
from radium226.jean_loup.app.controller.settings import NetworkSettings
from radium226.jean_loup.app.controller.system_clock import SystemClock
from radium226.jean_loup.app.pisugar.pisugar3 import Register

DAY = timedelta(days=1)
SETTINGS = {
    "timeLapse": {"enabled": True, "intervalInMinutes": 24 * 60},
    "wifiHotspot": {"name": "Plants", "password": "change-me"},
}


class FakeSystem(System):
    def __init__(self, slot: str = "a", last_upgrade: Upgrade | None = None) -> None:
        self.is_powered_off = False
        self.boot_id = str(uuid4())
        self.slot = slot
        self.last_upgrade = last_upgrade

    def power_off(self) -> None:
        self.is_powered_off = True

    def is_booting(self) -> bool:
        return False

    def is_running(self) -> bool:
        return True

    def is_stopping(self) -> bool:
        return self.is_powered_off

    def read_boot_id(self) -> str:
        return self.boot_id

    def read_slot(self) -> str:
        return self.slot

    def read_last_upgrade(self) -> Upgrade | None:
        return self.last_upgrade


class FakeClock(SystemClock):
    def is_synchronized(self) -> bool:
        return True


class Machine:
    """A controller with fake services. Each start is like a boot."""

    def __init__(self, folder_path: Path, start_service: StartService) -> None:
        self.folder_path = folder_path
        self.first_settings_file_path = folder_path / "first-settings.json"
        self.state_folder_path = folder_path / "state"
        self.state_folder_path.mkdir()
        self.pisugar = create_fake_pisugar(self.state_folder_path)
        for name, command in FAKE_SERVICES.items():
            start_service(name, *command, self.state_folder_path)

    def plan(self, next_picture_at: datetime, alarm_at: datetime | None, **time_lapse: object) -> None:
        settings = {
            "timeLapse": SETTINGS["timeLapse"] | time_lapse,
            "wifiHotspot": SETTINGS["wifiHotspot"] | {"enabled": True},
        }
        (self.folder_path / "settings.json").write_text(json.dumps(settings))
        (self.folder_path / "schedule.json").write_text(json.dumps({"nextPictureAt": format_date(next_picture_at)}))
        if alarm_at is not None:
            self.pisugar.write_alarm(alarm_at.time().replace(microsecond=0))

    def boot(self, system: FakeSystem | None = None) -> Controller:
        controller = Controller(
            self.folder_path,
            self.first_settings_file_path,
            Services(Camera(), PiSugar(), WifiHotspot(), WifiClient(), system or FakeSystem(), FakeClock()),
        )
        # Nothing runs in the background, so that the tests decide when
        run_in_background = patch.object(controller_module, "_run_in_background")
        with run_in_background, patch.object(controller.networks, "change") as change_networks:
            controller.start()
        if change_networks.called:
            controller.networks.wifi_hotspot_settings, controller.networks.wifi_client_settings = (
                change_networks.call_args.args
            )
            controller.networks.apply()
        with patch.object(controller_module, "UPGRADE_CONFIRMATION_DELAY", 0):
            controller.do_what_is_due()
        return controller

    @property
    def is_wifi_hotspot_on(self) -> bool:
        return (self.state_folder_path / "wifi-hotspot.json").exists()

    @property
    def wifi_hotspot_channel(self) -> int | None:
        return json.loads((self.state_folder_path / "wifi-hotspot.json").read_text())["channel"]


@pytest.fixture
def machine(tmp_path: Path, start_service: StartService) -> Machine:
    return Machine(tmp_path, start_service)


def is_powered_off(controller: Controller) -> bool:
    assert isinstance(controller.services.system, FakeSystem)
    return controller.services.system.is_powered_off


def test_the_alarm_takes_a_picture_and_powers_off(machine: Machine) -> None:
    # Even if the boot was slow
    alarm_at = datetime.now(UTC).replace(microsecond=0) - timedelta(seconds=75)
    machine.plan(next_picture_at=alarm_at, alarm_at=alarm_at)
    controller = machine.boot()
    assert [picture.intent for picture in controller.pictures.list_all()] == [Intent.TIME_LAPSE]
    assert controller.settings.time_lapse.next_picture_at == alarm_at + DAY
    assert machine.pisugar.read_alarm() == alarm_at.time()
    assert is_powered_off(controller)
    assert not machine.is_wifi_hotspot_on


def test_the_machine_powers_off_even_if_the_camera_fails(machine: Machine) -> None:
    (machine.state_folder_path / "broken").touch()
    alarm_at = datetime.now(UTC).replace(microsecond=0)
    machine.plan(next_picture_at=alarm_at, alarm_at=alarm_at)
    controller = machine.boot()
    assert controller.pictures.list_all() == []
    assert controller.settings.time_lapse.next_picture_at == alarm_at + DAY
    assert is_powered_off(controller)


def test_an_interval_of_25_hours(machine: Machine) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    machine.plan(next_picture_at=now, alarm_at=now, intervalInMinutes=25 * 60)
    controller = machine.boot()
    assert controller.settings.time_lapse.next_picture_at == now + timedelta(hours=25)

    # The next day, the alarm rings but nothing is due
    last_run = {"onAt": format_date(now - DAY), "startedByAlarm": False}
    (machine.folder_path / "last-run.json").write_text(json.dumps(last_run))
    machine.plan(next_picture_at=now + DAY, alarm_at=now, intervalInMinutes=25 * 60)
    controller = machine.boot()
    assert len(controller.pictures.list_all()) == 1
    assert is_powered_off(controller)


def test_the_machine_stays_on_when_somebody_starts_it(machine: Machine) -> None:
    now = datetime.now(UTC)
    machine.plan(next_picture_at=now + timedelta(hours=5), alarm_at=now + timedelta(hours=5))
    controller = machine.boot()
    assert controller.pictures.list_all() == []
    assert not is_powered_off(controller)
    assert machine.is_wifi_hotspot_on


def test_a_disabled_time_lapse_does_nothing(machine: Machine) -> None:
    now = datetime.now(UTC)
    machine.plan(next_picture_at=now - DAY, alarm_at=None, enabled=False)
    controller = machine.boot()
    assert controller.pictures.list_all() == []
    assert not is_powered_off(controller)


def test_the_machine_stays_on_when_the_pisugar_does_not_respond(machine: Machine) -> None:
    now = datetime.now(UTC)
    machine.plan(next_picture_at=now, alarm_at=now)
    (machine.state_folder_path / "registers.json").unlink()
    with patch.object(controller_module, "PISUGAR_START_TIMEOUT", 0):
        controller = machine.boot()
    assert len(controller.pictures.list_all()) == 1
    assert not is_powered_off(controller)
    assert controller.get_status().battery_percentage is None


def test_the_clock_is_saved_as_soon_as_the_pisugar_responds(machine: Machine) -> None:
    registers_file_path = machine.state_folder_path / "registers.json"
    registers = registers_file_path.read_text()
    registers_file_path.unlink()
    with patch.object(controller_module, "PISUGAR_START_TIMEOUT", 0):
        controller = machine.boot()

    registers_file_path.write_text(registers)
    machine.pisugar.write_clock(datetime.now(UTC) - DAY)
    controller.do_what_is_due()
    assert datetime.now(UTC) - machine.pisugar.read_clock() < timedelta(minutes=1)

    # Then only from time to time
    machine.pisugar.write_clock(datetime.now(UTC) - DAY)
    controller.do_what_is_due()
    assert datetime.now(UTC) - machine.pisugar.read_clock() > timedelta(hours=1)


def test_the_gesture_which_turns_the_machine_on_is_ignored(
    tmp_path: Path, machine: Machine, start_service: StartService
) -> None:
    press_button(machine.pisugar.device, 3)
    press_power_button(machine.pisugar.device)
    start_service("Controller", "jean-loup-controller", JEAN_LOUP_DATA_FOLDER=tmp_path)
    # Only the requests are enabled: the old one is forgotten
    wait_until(lambda: machine.pisugar.device.read(Register.POWER_BUTTON) == 0b0001_0000)
    assert machine.pisugar.device.read(Register.TAP) == 0
    with connect("Controller", timeout=30) as controller:
        # More than the period of the button
        time.sleep(1)
        assert not controller.GetTimeLapse()["timeLapse"]["enabled"]

        # The next one counts
        press_button(machine.pisugar.device, 3)
        wait_until(lambda: controller.GetTimeLapse()["timeLapse"]["enabled"])


def test_the_pisugar_can_respond_late(machine: Machine) -> None:
    alarm_at = datetime.now(UTC).replace(microsecond=0)
    machine.plan(next_picture_at=alarm_at, alarm_at=alarm_at)
    get_status = PiSugar.get_status
    errors = iter([ServiceFailedError("NotResponding", "Remote I/O error")] * 2)

    def get_status_late(pisugar: PiSugar) -> PiSugarStatus:
        if (error := next(errors, None)) is not None:
            raise error
        return get_status(pisugar)

    with (
        patch.object(PiSugar, "get_status", get_status_late),
        patch.object(controller_module, "PISUGAR_RETRY_DELAY", 0),
    ):
        controller = machine.boot()
    assert is_powered_off(controller)


def test_a_reboot_just_after_the_start_of_the_time_lapse(machine: Machine) -> None:
    controller = machine.boot()
    controller.handle_gesture("long_tap")
    controller.do_what_is_due()
    controller = machine.boot()
    assert not is_powered_off(controller)
    assert machine.is_wifi_hotspot_on is controller.settings.wifi_hotspot.enabled


def test_a_reboot_just_after_a_picture(machine: Machine) -> None:
    # Somebody has started the machine, and the alarm rings for nothing
    now = datetime.now(UTC).replace(microsecond=0)
    machine.plan(next_picture_at=now + timedelta(hours=5), alarm_at=now + timedelta(hours=5))
    controller = machine.boot()
    controller.set_time_lapse(enabled=True, interval=DAY, first_picture_at=now + timedelta(seconds=2))
    time.sleep(2)
    controller.do_what_is_due()
    assert len(controller.pictures.list_all()) == 1
    assert not is_powered_off(machine.boot())


def test_the_alarm_starts_the_machine_several_times(machine: Machine) -> None:
    for delay in (3, 2, 1):
        alarm_at = datetime.now(UTC).replace(microsecond=0) - timedelta(minutes=delay)
        machine.plan(next_picture_at=alarm_at, alarm_at=alarm_at)
        # It was off when the alarm rang
        last_run = {"onAt": format_date(alarm_at - timedelta(minutes=4)), "startedByAlarm": False}
        (machine.folder_path / "last-run.json").write_text(json.dumps(last_run))
        assert is_powered_off(machine.boot())
    # It remembers that it has powered off
    assert not json.loads((machine.folder_path / "last-run.json").read_text())["startedByAlarm"]


def test_an_unreadable_last_run_is_ignored(machine: Machine) -> None:
    alarm_at = datetime.now(UTC).replace(microsecond=0)
    machine.plan(next_picture_at=alarm_at, alarm_at=alarm_at)
    (machine.folder_path / "last-run.json").write_text("{")
    assert is_powered_off(machine.boot())


def test_the_button(machine: Machine) -> None:
    controller = machine.boot()
    controller.handle_gesture("long_tap")
    assert controller.settings.time_lapse.enabled
    assert machine.pisugar.read_alarm() is not None
    controller.handle_gesture("double_tap")
    assert not controller.settings.time_lapse.enabled
    assert machine.pisugar.read_alarm() is None
    controller.handle_gesture("single_tap")
    assert [picture.intent for picture in controller.pictures.list_all()] == [Intent.AD_HOC]


def test_the_power_button(machine: Machine) -> None:
    controller = machine.boot()
    controller.handle_gesture("long_tap")
    # Not directly: the service is using the LEDs at the same time
    controller.services.pisugar.set_alarm(None)
    controller.is_alarm_saved = False
    controller.handle_gesture("power_off")
    assert is_powered_off(controller)
    # The next picture will still be taken
    assert machine.pisugar.read_alarm() is not None


@pytest.mark.parametrize(
    ("gesture", "signals"),
    [
        ("single_tap", ["seen", "done"]),
        ("double_tap", ["stopped"]),
        ("long_tap", ["started"]),
        ("power_off", ["powering_off"]),
    ],
)
def test_the_leds_confirm_each_gesture(machine: Machine, gesture: str, signals: list[str]) -> None:
    controller = machine.boot()
    with patch.object(PiSugar, "show_signal") as show_signal:
        controller.handle_gesture(gesture)
    assert [call.args[0] for call in show_signal.call_args_list] == signals


def test_the_leds_show_that_a_picture_has_failed(machine: Machine) -> None:
    controller = machine.boot()
    (machine.state_folder_path / "broken").touch()
    with patch.object(PiSugar, "show_signal") as show_signal:
        controller.handle_gesture("single_tap")
    assert [call.args[0] for call in show_signal.call_args_list] == ["seen", "failed"]


def test_the_gestures_work_without_the_leds(machine: Machine) -> None:
    controller = machine.boot()
    with patch.object(PiSugar, "show_signal", side_effect=ServiceFailedError("NotResponding", "broken")):
        controller.handle_gesture("single_tap")
    assert len(controller.pictures.list_all()) == 1


def test_the_first_settings_are_only_imported_once(machine: Machine) -> None:
    machine.first_settings_file_path.write_text(json.dumps(SETTINGS))
    controller = machine.boot()
    assert controller.settings.wifi_hotspot.name == "Plants"
    assert controller.settings.wifi_hotspot.enabled
    assert controller.settings.time_lapse.enabled
    assert controller.settings.time_lapse.next_picture_at is not None

    # What is changed later is not undone by a reboot
    controller.set_time_lapse(enabled=False, interval=DAY, first_picture_at=None)
    assert not machine.boot().settings.time_lapse.enabled

    # Unless there are new ones
    machine.first_settings_file_path.write_text(json.dumps(SETTINGS | {"wifiHotspot": {"password": "other-password"}}))
    controller = machine.boot()
    assert controller.settings.wifi_hotspot.password == "other-password"  # noqa: S105
    assert controller.settings.time_lapse.enabled


@pytest.mark.parametrize(
    "content",
    [
        "{",
        "[]",
        '{"timeLapse": 3}',
        '{"wifiHotspot": {"password": "short"}}',
        '{"wifiClient": {"password": "tomatoes"}}',
    ],
)
def test_wrong_first_settings_are_ignored(machine: Machine, content: str) -> None:
    machine.first_settings_file_path.write_text(content)
    assert not machine.boot().settings.wifi_hotspot.enabled


def test_a_network_keeps_its_password(machine: Machine) -> None:
    controller = machine.boot()
    for set_network in (controller.set_wifi_hotspot, controller.set_wifi_client):
        set_network(enabled=True, name="Balcony", password="tomatoes")  # noqa: S106
        set_network(enabled=False, name="Balcony", password=None)
        assert set_network(enabled=True, name="Garden", password=None) == NetworkSettings(
            enabled=True,
            name="Garden",
            password="tomatoes",  # noqa: S106
        )


def test_the_service(tmp_path: Path, machine: Machine, start_service: StartService) -> None:
    start_service("Controller", "jean-loup-controller", JEAN_LOUP_DATA_FOLDER=tmp_path)
    with connect("Controller", timeout=30) as controller:
        assert controller.GetStatus()["batteryPercentage"] == 87
        picture = controller.TakePicture()["picture"]
        assert controller.ListPictures() == {"pictures": [picture]}
        expect_error(controller.GenerateVideo, "NoPicture")

        next_picture_at = format_date(datetime.now(UTC) + timedelta(hours=2))
        time_lapse = controller.SetTimeLapse(True, 90, next_picture_at)["timeLapse"]  # noqa: FBT003
        assert time_lapse == {"enabled": True, "intervalInMinutes": 90, "nextPictureAt": next_picture_at}
        assert controller.GetTimeLapse()["timeLapse"] == time_lapse
        expect_error(lambda: controller.SetTimeLapse(True, 0, None), "InvalidTimeLapse")  # noqa: FBT003
        expect_error(lambda: controller.SetTimeLapse(True, 90, "tomorrow"), "InvalidTimeLapse")  # noqa: FBT003

        wifi_hotspot = {"enabled": True, "name": "Balcony", "hasPassword": True}
        assert controller.ListWifiHotspotDevices() == {"devices": []}
        expect_error(lambda: controller.SetWifiHotspot(True, "Balcony", None), "InvalidPassword")  # noqa: FBT003
        controller.SetWifiHotspot(True, "Balcony", "tomatoes")  # noqa: FBT003
        assert controller.GetWifiHotspot() == {"wifiHotspot": wifi_hotspot}
        expect_error(lambda: controller.SetWifiHotspot(True, "Balcony", "short"), "InvalidPassword")  # noqa: FBT003
        wait_until(lambda: machine.is_wifi_hotspot_on)
        assert controller.ListWifiHotspotDevices() == {"devices": DEVICES}

        # The hotspot follows the channel of the client
        wifi_client = {"enabled": True, "name": "Home", "hasPassword": True}
        controller.SetWifiClient(True, "Home", "cucumbers")  # noqa: FBT003
        assert controller.GetWifiClient() == {"wifiClient": wifi_client}
        expect_error(lambda: controller.SetWifiClient(True, "", None), "InvalidName")  # noqa: FBT003
        wait_until(lambda: machine.wifi_hotspot_channel == CHANNEL)
        assert controller.GetStatus()["wifiClient"] == {"state": "connected", "address": "192.168.1.50"}
        controller.SetWifiClient(False, "Home", None)  # noqa: FBT003
        wait_until(lambda: controller.GetStatus()["wifiClient"] == {"state": "off"})
        assert machine.is_wifi_hotspot_on

        (machine.state_folder_path / "broken").touch()
        expect_error(controller.TakePicture, "CameraFailed")
        expect_error(controller.PowerOff, "PowerOffFailed")


def test_the_picture_is_taken_on_time_while_the_machine_is_on(
    tmp_path: Path, machine: Machine, start_service: StartService
) -> None:
    now = datetime.now(UTC)
    machine.plan(next_picture_at=now + timedelta(seconds=4), alarm_at=None)
    start_service("Controller", "jean-loup-controller", JEAN_LOUP_DATA_FOLDER=tmp_path)
    assert not list((tmp_path / "pictures").glob("*.jpg"))
    wait_until(lambda: list((tmp_path / "pictures").glob("*_time_lapse.jpg")))


def test_the_video_is_only_made_again_after_a_new_picture(machine: Machine) -> None:
    controller = machine.boot()
    for _ in range(3):
        controller.take_picture(Intent.TIME_LAPSE)
    video_file_path = controller.generate_video()
    written_at = video_file_path.stat().st_mtime_ns
    assert controller.generate_video() == video_file_path
    assert video_file_path.stat().st_mtime_ns == written_at
    ffprobe = ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,nb_frames", "-of", "csv=p=0"]
    size = subprocess.check_output([*ffprobe, video_file_path], text=True)
    assert size.strip() == "h264,960,720,3"

    controller.take_picture(Intent.TIME_LAPSE)
    assert controller.generate_video() != video_file_path
    assert not video_file_path.exists()


def expect_error(call: Callable[[], object], expected_name: str) -> None:
    with pytest.raises(varlink.VarlinkError) as error:
        call()
    assert error_name(error.value) == expected_name
