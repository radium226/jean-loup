from datetime import UTC, datetime, time
from pathlib import Path
from unittest.mock import patch

import pytest
import varlink
from conftest import FAKE_SERVICES, StartService
from fakes.pisugar import create_fake_pisugar

from radium226.jean_loup.app.common.varlink import connect, error_name
from radium226.jean_loup.app.pisugar import smbus
from radium226.jean_loup.app.pisugar.pisugar3 import EVERY_DAY, OUTPUT_ENABLED, WRITE_ALLOWED, Device, Register

DATE = datetime(2026, 12, 31, 23, 59, 58, tzinfo=UTC)


def test_the_clock_and_the_alarm_are_kept(tmp_path: Path) -> None:
    pisugar = create_fake_pisugar(tmp_path)
    pisugar.write_clock(DATE)
    assert pisugar.read_clock() == DATE
    # The digits are the ones of the decimal number
    assert pisugar.device.read(Register.CLOCK_MINUTE) == 0x59
    assert pisugar.device.read(Register.CLOCK_WEEKDAY) == 4

    assert pisugar.read_alarm() is None
    pisugar.write_alarm(time(7, 30))
    assert pisugar.read_alarm() == time(7, 30)
    assert pisugar.device.read(Register.ALARM_WEEKDAYS) == EVERY_DAY
    pisugar.disable_alarm()
    assert pisugar.read_alarm() is None


@pytest.mark.parametrize(("impossible_count", "is_read"), [(1, True), (1000, False)])
def test_an_impossible_clock_is_read_again(tmp_path: Path, impossible_count: int, is_read: bool) -> None:  # noqa: FBT001
    pisugar = create_fake_pisugar(tmp_path)
    pisugar.write_clock(DATE)
    read = pisugar.device.read
    values = iter([0x3B] * impossible_count)
    with patch.object(pisugar.device, "read", lambda register: next(values, None) or read(register)):
        if is_read:
            assert pisugar.read_clock() == DATE
        else:
            with pytest.raises(ValueError, match="3b"):
                pisugar.read_clock()


@pytest.mark.parametrize(("error_count", "is_written"), [(2, True), (3, False)])
def test_a_missed_call_is_done_again(error_count: int, is_written: bool) -> None:  # noqa: FBT001
    errors = [OSError(5, "Input/output error")] * error_count
    device = smbus.I2CDevice(bus=1, address=0x57)
    with patch.object(smbus, "ioctl", side_effect=[*errors, 0]) as ioctl, patch.object(smbus, "RETRY_DELAY", 0):
        if is_written:
            device.write(Register.CLOCK_HOUR, 0x12)
        else:
            with pytest.raises(OSError, match="Input/output error"):
                device.write(Register.CLOCK_HOUR, 0x12)
    assert ioctl.call_count == 3


def test_nothing_can_be_written_by_mistake(tmp_path: Path) -> None:
    pisugar = create_fake_pisugar(tmp_path)
    pisugar.device.write(Register.ALARM_HOUR, 0x12)
    assert pisugar.device.read(Register.ALARM_HOUR) == 0


def test_cutting_the_power_only_changes_the_output(tmp_path: Path) -> None:
    pisugar = create_fake_pisugar(tmp_path)
    with pisugar._write_allowed():  # noqa: SLF001
        pisugar.device.write(Register.CONTROL, 0b1110_0001)
    pisugar.cut_power(10)
    assert pisugar.device.read(Register.CONTROL) == 0b1110_0001 & ~OUTPUT_ENABLED
    assert pisugar.device.read(Register.POWER_OFF_DELAY) == 10


def test_the_service(tmp_path: Path, start_service: StartService) -> None:
    fake_pisugar = create_fake_pisugar(tmp_path)
    start_service("PiSugar", *FAKE_SERVICES["PiSugar"], tmp_path)
    with connect("PiSugar", timeout=10) as pisugar:
        pisugar.SetAlarm("07:30:00")
        pisugar.SetClock("2026-12-31T23:59:58Z")
        assert pisugar.GetStatus() == {
            "now": "2026-12-31T23:59:58Z",
            "batteryPercentage": 87,
            "alarmTime": "07:30:00",
        }

    with connect("PiSugar", timeout=10) as pisugar:
        replies = pisugar.WatchButton(_more=True)
        for value, gesture in ((1, "single_tap"), (3, "long_tap")):
            press_button(fake_pisugar.device, value)
            assert next(replies) == {"button": {"gesture": gesture}}

        # The power button doesn't cut the power anymore. It's not also the tap of the same press
        assert fake_pisugar.device.read(Register.POWER_BUTTON) == 0b0001_0000
        press_button(fake_pisugar.device, 3)
        press_power_button(fake_pisugar.device)
        assert next(replies) == {"button": {"gesture": "power_off"}}
        assert fake_pisugar.device.read(Register.POWER_BUTTON) == 0b0001_0000
        assert fake_pisugar.device.read(Register.TAP) == 0


def press_button(device: Device, value: int) -> None:
    for register, register_value in ((Register.WRITE_PROTECTION, 0x29), (Register.TAP, value)):
        device.write(register, register_value)


def press_power_button(device: Device) -> None:
    device.write(Register.WRITE_PROTECTION, WRITE_ALLOWED)
    device.write(Register.POWER_BUTTON, device.read(Register.POWER_BUTTON) | 0b0000_1000)


def test_the_power_button_only_changes_its_own_bits(tmp_path: Path) -> None:
    pisugar = create_fake_pisugar(tmp_path)
    with pisugar._write_allowed():  # noqa: SLF001
        pisugar.device.write(Register.POWER_BUTTON, 0b0100_1000)
    # A request doesn't count as long as they are not enabled
    assert pisugar.read_gesture() is None
    pisugar.forget_gestures()
    assert pisugar.device.read(Register.POWER_BUTTON) == 0b0100_0000
    pisugar.enable_power_off_requests()
    assert pisugar.device.read(Register.POWER_BUTTON) == 0b0101_0000


def test_the_service_runs_without_any_pisugar(start_service: StartService) -> None:
    start_service("PiSugar", "jean-loup-pisugar", JEAN_LOUP_I2C_BUS="99")
    for _ in range(2):
        with connect("PiSugar", timeout=10) as pisugar, pytest.raises(varlink.VarlinkError) as error:
            pisugar.GetStatus()
        assert error_name(error.value) == "NotResponding"
