import os
from collections.abc import Generator
from contextlib import contextmanager

from radium226.jean_loup.app.pisugar.pisugar3 import I2C_ADDRESS, PiSugar3
from radium226.jean_loup.app.pisugar.smbus import I2CDevice

DEFAULT_I2C_BUS = "1"  # The one of the pins of the Raspberry Pi


def i2c_bus() -> int:
    return int(os.environ.get("JEAN_LOUP_I2C_BUS", DEFAULT_I2C_BUS))


@contextmanager
def connect_to_pisugar() -> Generator[PiSugar3]:
    with I2CDevice(i2c_bus(), I2C_ADDRESS) as device:
        yield PiSugar3(device)
