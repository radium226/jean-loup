import json
import os
import pwd
import socket
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from conftest import StartService
from test_controller import FakeSystem, Machine

from radium226.jean_loup.app.common.dates import format_date
from radium226.jean_loup.app.controller import controller as controller_module
from radium226.jean_loup.app.controller import events as events_module
from radium226.jean_loup.app.controller import service
from radium226.jean_loup.app.controller.clients import Device, ServiceFailedError, Upgrade
from radium226.jean_loup.app.controller.controller import Controller
from radium226.jean_loup.app.controller.events import EventKind, Events, Source
from radium226.jean_loup.app.controller.visitors import Visitors

INTERVAL = timedelta(hours=24)


@pytest.fixture
def machine(tmp_path: Path, start_service: StartService) -> Machine:
    return Machine(tmp_path, start_service)


def describe(controller: Controller) -> list[str]:
    """Return the events from the oldest, like "powered_on alarm"."""
    events = reversed(controller.events.list_latest(100))
    return [
        " ".join([event.kind, *([str(event.details["source"])] if "source" in event.details else [])])
        for event in events
    ]


def test_the_events_are_kept(tmp_path: Path) -> None:
    Events(tmp_path).add(EventKind.POWERED_ON, source=Source.ALARM)
    events = Events(tmp_path)
    events.add(EventKind.WIFI_CLIENT_CHANGED, name="Été 🪴", enabled=True, source=None)
    events.add(EventKind.POWERED_OFF)
    latest, *others = events.list_latest(2)
    assert (latest.id, latest.kind, latest.details) == (3, EventKind.POWERED_OFF, {})
    assert [(event.id, event.details) for event in others] == [(2, {"name": "Été 🪴", "enabled": True})]
    assert [event.id for event in events.list_latest(2, before=2)] == [1]
    assert events.list_latest(0) == []


def test_a_damaged_file_is_still_read(tmp_path: Path) -> None:
    events = Events(tmp_path)
    events.add(EventKind.POWERED_ON)
    with events.file_path.open("ab") as file:
        file.write(
            b'\x00\xff\n[]\n{"id": null}\n{"id": 8, "happenedAt": "2027-01-01T00:00:00Z", "kind": "from_the_future"}\n'
        )
        file.write(b'{"id": 2, "happenedAt": "2027-')  # The power was cut
    events = Events(tmp_path)
    events.add(EventKind.POWERED_OFF)
    assert [event.kind for event in events.list_latest(10)] == [EventKind.POWERED_OFF, EventKind.POWERED_ON]


def test_the_oldest_events_are_deleted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(events_module, "LARGEST_COUNT", 5)
    monkeypatch.setattr(events_module, "EXTRA_COUNT", 2)
    events = Events(tmp_path)
    for _ in range(8):
        events.add(EventKind.PICTURE_TAKEN)
    assert [event.id for event in events.list_latest(10)] == [8, 7, 6, 5, 4, 3]
    assert [event.id for event in Events(tmp_path).list_latest(1)] == [8]


def test_an_event_which_can_not_be_kept_prevents_nothing(machine: Machine) -> None:
    (machine.folder_path / "events.jsonl").mkdir()
    now = datetime.now(UTC).replace(microsecond=0)
    machine.plan(next_picture_at=now, alarm_at=now)
    controller = machine.boot()
    assert len(controller.pictures.list_all()) == 1
    assert isinstance(controller.services.system, FakeSystem)
    assert controller.services.system.is_powered_off


def test_a_picture_of_the_time_lapse(machine: Machine) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    machine.plan(next_picture_at=now, alarm_at=now)
    controller = machine.boot()
    controller.stop()
    assert describe(controller) == ["powered_on alarm", "picture_taken time_lapse", "powered_off time_lapse"]
    picture_event = controller.events.list_latest(2)[1]
    assert picture_event.details["pictureId"] == controller.pictures.list_all()[0].id


def test_a_picture_which_fails(machine: Machine) -> None:
    (machine.state_folder_path / "broken").touch()
    controller = machine.boot()
    controller.handle_gesture("single_tap")
    event = controller.events.list_latest(1)[0]
    assert event.kind is EventKind.PICTURE_FAILED
    assert event.details == {"source": "button", "reason": "camera_failed"}


def test_the_time_lapse(machine: Machine) -> None:
    controller = machine.boot()
    controller.handle_gesture("double_tap")  # It was already stopped
    controller.handle_gesture("long_tap")
    controller.set_time_lapse(enabled=True, interval=INTERVAL / 2, first_picture_at=None, source=Source.WEBSITE)
    assert controller.events.list_latest(1)[0].details["intervalInMinutes"] == 12 * 60
    controller.set_time_lapse(enabled=False, interval=INTERVAL, first_picture_at=None, source=Source.COMMAND)
    assert describe(controller) == [
        "powered_on somebody",
        "time_lapse_started button",
        "time_lapse_changed website",
        "time_lapse_stopped command",
    ]


def test_the_passwords_are_never_in_the_events(machine: Machine) -> None:
    machine.first_settings_file_path.write_text(json.dumps({"wifiHotspot": {"name": "First", "password": "radishes"}}))
    controller = machine.boot()
    controller.set_wifi_hotspot(enabled=True, name="Balcony", password="tomatoes", source=Source.WEBSITE)  # noqa: S106
    controller.set_wifi_client(enabled=True, name="Home", password="cucumbers", source=Source.WEBSITE)  # noqa: S106
    assert describe(controller)[1:] == [
        "settings_imported",
        "wifi_hotspot_changed website",
        "wifi_client_changed website",
    ]
    assert controller.events.list_latest(1)[0].details == {"source": "website", "enabled": True, "name": "Home"}
    content = controller.events.file_path.read_text()
    assert not any(password in content for password in ("radishes", "tomatoes", "cucumbers"))


def test_the_power_is_cut(machine: Machine) -> None:
    machine.boot()
    # The machine was still on half an hour later
    events_file_path = machine.folder_path / "events.jsonl"
    event = json.loads(events_file_path.read_text())
    on_at = datetime.now(UTC).replace(microsecond=0) - timedelta(hours=2)
    events_file_path.write_text(json.dumps(event | {"happenedAt": format_date(on_at - timedelta(minutes=30))}))
    last_run = {"onAt": format_date(on_at), "startedByAlarm": False}
    (machine.folder_path / "last-run.json").write_text(json.dumps(last_run))

    controller = machine.boot()
    assert describe(controller) == ["powered_on somebody", "stopped_unexpectedly", "powered_on somebody"]
    assert controller.events.list_latest(2)[1].happened_at == on_at


def test_only_the_service_is_restarted(machine: Machine) -> None:
    system = FakeSystem()
    machine.boot(system).stop()
    controller = machine.boot(system)
    assert describe(controller) == ["powered_on somebody"]

    # Without the controller, like with systemctl poweroff
    system.is_powered_off = True
    controller.stop()
    assert describe(machine.boot()) == ["powered_on somebody", "powered_off", "powered_on somebody"]


def test_a_power_off_which_fails(machine: Machine) -> None:
    controller = machine.boot()
    error = ServiceFailedError("NotRunning", "")
    with patch.object(FakeSystem, "power_off", side_effect=error), pytest.raises(ServiceFailedError):
        controller.power_off(Source.WEBSITE)
    controller.stop()
    assert describe(controller) == ["powered_on somebody"]


@pytest.mark.parametrize(("slot", "expected_kind"), [("b", "system_upgraded"), ("a", "upgrade_cancelled")])
def test_an_upgrade(machine: Machine, slot: str, expected_kind: str) -> None:
    # It's ready, but something prevents the reboot
    system = FakeSystem("a")
    system.last_upgrade = upgrade = Upgrade("b", "12", system.boot_id)
    controller = machine.boot(system)
    assert describe(controller) == ["powered_on somebody"]
    system.is_powered_off = True
    controller.stop()

    with patch.object(FakeSystem, "is_running", return_value=False):
        controller = machine.boot(FakeSystem(slot, upgrade))
        assert (expected_kind in describe(controller)) is (slot == "a")  # The new slot isn't confirmed yet
    controller.do_what_is_due()
    controller.do_what_is_due()
    assert describe(controller)[-1] == expected_kind
    assert describe(machine.boot(FakeSystem(slot, upgrade))).count(expected_kind) == 1


def test_the_pisugar_fails(machine: Machine) -> None:
    registers_file_path = machine.state_folder_path / "registers.json"
    registers = registers_file_path.read_text()
    registers_file_path.unlink()
    with patch.object(controller_module, "PISUGAR_START_TIMEOUT", 0):
        controller = machine.boot()
    controller.do_what_is_due()
    assert describe(controller) == ["powered_on somebody", "pisugar_failed"]

    registers_file_path.write_text(registers)
    controller.do_what_is_due()
    registers_file_path.unlink()
    controller.set_time_lapse(enabled=True, interval=INTERVAL, first_picture_at=None)
    assert describe(controller)[2:] == ["time_lapse_started", "pisugar_failed"]


def test_the_website_is_known_by_its_user(monkeypatch: pytest.MonkeyPatch) -> None:
    client, server = socket.socketpair()
    with client, server:
        assert service.find_source(server) is Source.COMMAND
        monkeypatch.setattr(service, "WEBSITE_USER_NAME", pwd.getpwuid(os.getuid()).pw_name)
        assert service.find_source(server) is Source.WEBSITE


def test_the_devices_of_the_hotspot() -> None:
    visitors = Visitors()
    start = datetime(2027, 1, 2, 12, tzinfo=UTC)
    phone = Device("02:00:00:00:01:00", "10.42.0.101", "Pixel-9")
    unnamed = Device("02:00:00:00:02:00", "10.42.0.102", None)

    def look(seconds: int, *devices: Device) -> list[tuple[str | None, bool, int]]:
        moves = visitors.update(devices, start + timedelta(seconds=seconds))
        return [(move.device.name, move.is_connected, (move.happened_at - start).seconds) for move in moves]

    # It's announced once its name is known, but with the date of its arrival
    assert look(0, Device(phone.mac_address, None, None), unnamed) == []
    assert look(10, phone, unnamed) == [("Pixel-9", True, 0)]
    assert look(20, phone, unnamed) == []
    assert look(30, phone, unnamed) == [(None, True, 0)]
    # It only sleeps, then it really leaves
    assert look(40, unnamed) == []
    assert look(80, phone, unnamed) == []
    assert look(130, unnamed) == []
    assert look(140, unnamed) == [("Pixel-9", False, 80)]
    assert look(150, unnamed, phone) == [("Pixel-9", True, 150)]


def test_the_visitors_are_in_the_events(machine: Machine) -> None:
    controller = machine.boot()
    controller.set_wifi_hotspot(enabled=True, name="Balcony", password="tomatoes")  # noqa: S106
    controller.networks.apply()
    controller.look_for_devices()
    controller.handle_ssh_session(user="root", address="192.168.1.20", is_connected=True)
    controller.handle_ssh_session(user="root", address="192.168.1.20", is_connected=False)
    *_, device, connection, disconnection = reversed(controller.events.list_latest(10))
    assert (device.kind, device.details) == (EventKind.DEVICE_CONNECTED, {"name": "Pixel-9", "address": "10.42.0.101"})
    assert (connection.kind, disconnection.kind) == (EventKind.SSH_CONNECTED, EventKind.SSH_DISCONNECTED)
    assert connection.details == {"name": "root", "address": "192.168.1.20"}
