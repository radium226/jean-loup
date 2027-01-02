"""The registers of the PiSugar 3, as described by pisugar-core/src/pisugar3.rs in the sources of its server."""

import re
from collections.abc import Generator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime, time
from enum import IntEnum, StrEnum
from typing import Protocol

I2C_ADDRESS = 0x57


class Register(IntEnum):
    MODE = 0x01
    CONTROL = 0x02
    POWER_BUTTON = 0x03
    POWER_OFF_DELAY = 0x09
    TAP = 0x08
    WRITE_PROTECTION = 0x0B
    BATTERY_PERCENTAGE = 0x2A
    CLOCK_YEAR = 0x31
    CLOCK_MONTH = 0x32
    CLOCK_DAY = 0x33
    CLOCK_WEEKDAY = 0x34
    CLOCK_HOUR = 0x35
    CLOCK_MINUTE = 0x36
    CLOCK_SECOND = 0x37
    ALARM_CONTROL = 0x40
    ALARM_WEEKDAYS = 0x44
    ALARM_HOUR = 0x45
    ALARM_MINUTE = 0x46
    ALARM_SECOND = 0x47
    LEDS = 0xE0
    FIRMWARE_VERSION = 0xE2  # And the next ones: it's a text which ends with 0


LONGEST_FIRMWARE_VERSION = 14
BOOTLOADER_MODE = 0xF0  # In MODE: it has no firmware, because its update was interrupted

PLUGGED_IN = 0b1000_0000  # In CONTROL: the charger
OUTPUT_ENABLED = 0b0010_0000  # In CONTROL: the power of the machine
POWER_OFF_REQUESTS_ENABLED = 0b0001_0000  # In POWER_BUTTON: it asks, instead of cutting the power
POWER_OFF_REQUESTED = 0b0000_1000
TAP_MASK = 0b0000_0011
LEDS_MASK = 0b0000_1111
ALARM_ENABLED = 0b1000_0000
EVERY_DAY = 0b0111_1111  # The 7 days. The legacy application only had 6 of them
WRITE_ALLOWED = 0x29
WRITE_PROTECTED = 0x00

CLOCK_ATTEMPT_COUNT = 3  # The clock was impossible once, just after the start


class Gesture(StrEnum):
    SINGLE_TAP = "single_tap"
    DOUBLE_TAP = "double_tap"
    LONG_TAP = "long_tap"
    POWER_OFF = "power_off"


GESTURES = {1: Gesture.SINGLE_TAP, 2: Gesture.DOUBLE_TAP, 3: Gesture.LONG_TAP}


class Device(Protocol):
    def read(self, register: int) -> int: ...

    def write(self, register: int, value: int) -> None: ...


class PiSugar3:
    """The errors are the OSError of the device, or ValueError when what it says is impossible."""

    def __init__(self, device: Device) -> None:
        self.device = device

    @property
    def battery_percentage(self) -> int:
        return self.device.read(Register.BATTERY_PERCENTAGE)

    @property
    def is_plugged_in(self) -> bool:
        return bool(self.device.read(Register.CONTROL) & PLUGGED_IN)

    @property
    def firmware_version(self) -> str | None:
        """Return None when the last update of the firmware was interrupted."""
        if self.device.read(Register.MODE) == BOOTLOADER_MODE:
            return None
        version = ""
        for index in range(LONGEST_FIRMWARE_VERSION):
            character = self.device.read(Register.FIRMWARE_VERSION + index)
            if character == 0:
                break
            version += chr(character)
        # The real one starts with "v", unlike the name of its file
        match = re.fullmatch(r"v?(\d+(?:\.\d+)+)", version)
        if match is None:
            raise ValueError(f"Impossible version of the firmware: {version!r}")
        return match[1]

    def read_clock(self) -> datetime:
        for _ in range(CLOCK_ATTEMPT_COUNT - 1):
            with suppress(ValueError):
                return self._read_clock_once()
        return self._read_clock_once()

    def _read_clock_once(self) -> datetime:
        while True:
            second = self._read_decimal(Register.CLOCK_SECOND)
            now = datetime(
                2000 + self._read_decimal(Register.CLOCK_YEAR),
                self._read_decimal(Register.CLOCK_MONTH),
                self._read_decimal(Register.CLOCK_DAY),
                self._read_decimal(Register.CLOCK_HOUR),
                self._read_decimal(Register.CLOCK_MINUTE),
                second,
                tzinfo=UTC,
            )
            # Otherwise, the minute could have changed in the meantime
            if self._read_decimal(Register.CLOCK_SECOND) == second:
                return now

    def write_clock(self, now: datetime) -> None:
        now = now.astimezone(UTC)
        self._write_decimals(
            {
                Register.CLOCK_SECOND: now.second,
                Register.CLOCK_MINUTE: now.minute,
                Register.CLOCK_HOUR: now.hour,
                Register.CLOCK_WEEKDAY: now.isoweekday() % 7,
                Register.CLOCK_DAY: now.day,
                Register.CLOCK_MONTH: now.month,
                Register.CLOCK_YEAR: now.year - 2000,
            }
        )

    def read_alarm(self) -> time | None:
        if not self.device.read(Register.ALARM_CONTROL) & ALARM_ENABLED:
            return None
        return time(
            self._read_decimal(Register.ALARM_HOUR),
            self._read_decimal(Register.ALARM_MINUTE),
            self._read_decimal(Register.ALARM_SECOND),
        )

    def write_alarm(self, alarm_time: time) -> None:
        self._write_decimals(
            {
                Register.ALARM_HOUR: alarm_time.hour,
                Register.ALARM_MINUTE: alarm_time.minute,
                Register.ALARM_SECOND: alarm_time.second,
            }
        )
        with self._write_allowed():
            self.device.write(Register.ALARM_WEEKDAYS, EVERY_DAY)
            self._change_bits(Register.ALARM_CONTROL, ALARM_ENABLED, ALARM_ENABLED)
        # Nothing else would start the machine, so it has to be sure
        if self.read_alarm() != alarm_time:
            raise ValueError("The alarm has not been kept")

    def disable_alarm(self) -> None:
        with self._write_allowed():
            self._change_bits(Register.ALARM_CONTROL, ALARM_ENABLED, 0)

    def enable_power_off_requests(self) -> None:
        """Otherwise, the power button cuts the power without telling anybody."""
        with self._write_allowed():
            self._change_bits(Register.POWER_BUTTON, POWER_OFF_REQUESTS_ENABLED, POWER_OFF_REQUESTS_ENABLED)

    def forget_gestures(self) -> None:
        with self._write_allowed():
            self._change_bits(Register.TAP, TAP_MASK, 0)
            self._change_bits(Register.POWER_BUTTON, POWER_OFF_REQUESTED, 0)

    def read_gesture(self) -> Gesture | None:
        """Return what has been done with the button since the last time."""
        request_mask = POWER_OFF_REQUESTS_ENABLED | POWER_OFF_REQUESTED
        if self.device.read(Register.POWER_BUTTON) & request_mask == request_mask:
            # The tap may be the same press
            self.forget_gestures()
            return Gesture.POWER_OFF
        gesture = GESTURES.get(self.device.read(Register.TAP) & TAP_MASK)
        if gesture is not None:
            with self._write_allowed():
                self._change_bits(Register.TAP, TAP_MASK, 0)
        return gesture

    def write_leds(self, leds: int) -> None:
        with self._write_allowed():
            self._change_bits(Register.LEDS, LEDS_MASK, leds)

    def cut_power(self, delay_in_seconds: int) -> None:
        with self._write_allowed():
            self.device.write(Register.POWER_OFF_DELAY, delay_in_seconds)
            self._change_bits(Register.CONTROL, OUTPUT_ENABLED, 0)

    @contextmanager
    def _write_allowed(self) -> Generator[None]:
        self.device.write(Register.WRITE_PROTECTION, WRITE_ALLOWED)
        try:
            yield
        finally:
            self.device.write(Register.WRITE_PROTECTION, WRITE_PROTECTED)

    def _change_bits(self, register: Register, mask: int, value: int) -> None:
        """Change some of the bits of a register, and keep the other ones."""
        self.device.write(register, self.device.read(register) & ~mask | value)

    def _read_decimal(self, register: Register) -> int:
        """Read a number whose digits are written in hexadecimal: 0x59 is 59."""
        return int(f"{self.device.read(register):x}")

    def _write_decimals(self, values: dict[Register, int]) -> None:
        with self._write_allowed():
            for register, value in values.items():
                self.device.write(register, int(str(value), 16))
