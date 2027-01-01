from pathlib import Path

import pytest

from radium226.jean_loup.app.camera import sensor
from radium226.jean_loup.app.camera.sensor import NAME, Sensor

DEVICE_NAME = "10-0010"


@pytest.fixture
def bus_folder_path(tmp_path: Path) -> Path:
    """Create a bus like the one of Linux, where the sensor hasn't answered."""
    for device_name, name in ((DEVICE_NAME, NAME), ("1-0057", "pisugar")):
        device_folder_path = tmp_path / "devices" / device_name
        device_folder_path.mkdir(parents=True)
        (device_folder_path / "name").write_text(f"{name}\n")
    (tmp_path / "drivers" / NAME).mkdir(parents=True)
    return tmp_path


def test_the_driver_tries_again_when_the_sensor_did_not_answer(bus_folder_path: Path) -> None:
    camera_sensor = Sensor(bus_folder_path)
    assert not camera_sensor.is_connected
    assert camera_sensor.connect()
    assert (bus_folder_path / "drivers" / NAME / "bind").read_text() == DEVICE_NAME


def test_nothing_is_done_when_the_sensor_already_works(bus_folder_path: Path) -> None:
    (bus_folder_path / "devices" / DEVICE_NAME / "driver").mkdir()
    camera_sensor = Sensor(bus_folder_path)
    assert camera_sensor.is_connected
    assert not camera_sensor.connect()
    assert not (bus_folder_path / "drivers" / NAME / "bind").exists()


def test_nothing_is_done_without_any_bus(tmp_path: Path) -> None:
    assert not Sensor(tmp_path).connect()
    assert not Sensor(tmp_path).is_connected


def test_it_does_not_try_all_the_time(bus_folder_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (bus_folder_path / "drivers" / NAME / "bind").mkdir()  # Like a sensor which doesn't answer: it can't be written
    camera_sensor = Sensor(bus_folder_path)
    assert not camera_sensor.connect()
    (bus_folder_path / "drivers" / NAME / "bind").rmdir()
    assert not camera_sensor.connect()  # Too early

    now = sensor.time.monotonic()
    monkeypatch.setattr(sensor.time, "monotonic", lambda: now + sensor.RETRY_DELAY)
    assert camera_sensor.connect()
