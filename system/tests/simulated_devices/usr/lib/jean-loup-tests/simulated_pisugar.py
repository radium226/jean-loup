"""i2c-stub forgets its registers when the machine stops, unlike a real PiSugar. So they are kept in a file."""

import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from radium226.jean_loup.app.pisugar.pisugar3 import I2C_ADDRESS, PiSugar3, Register
from radium226.jean_loup.app.pisugar.smbus import I2CDevice

REGISTERS_FILE_PATH = Path("/data/simulated-pisugar")
REGISTER_COUNT = 256
BATTERY_PERCENTAGE = 87
FIRMWARE_VERSION = "v1.3.4"


def main(action: str) -> None:
    while not Path("/dev/i2c-0").exists():
        time.sleep(0.1)
    with I2CDevice(0, I2C_ADDRESS) as device:
        if action == "stop":
            REGISTERS_FILE_PATH.write_bytes(bytes(device.read(register) for register in range(REGISTER_COUNT)))
            return
        if REGISTERS_FILE_PATH.exists():
            for register, value in enumerate(REGISTERS_FILE_PATH.read_bytes()):
                device.write(register, value)
        device.write(Register.BATTERY_PERCENTAGE, BATTERY_PERCENTAGE)
        for index, character in enumerate(FIRMWARE_VERSION):
            device.write(Register.FIRMWARE_VERSION + index, ord(character))
        # Its clock continues when the machine is off
        PiSugar3(device).write_clock(datetime.now(UTC))


main(sys.argv[1])
