import os
from collections.abc import Generator
from contextlib import contextmanager

from radium226.jean_loup.app.pisugar.pisugar3 import I2C_ADDRESS, PiSugar3
from radium226.jean_loup.app.pisugar.smbus import I2CDevice

DEFAULT_I2C_BUS = "1"  # The one of the pins of the Raspberry Pi


@contextmanager
def connect_to_pisugar() -> Generator[PiSugar3]:
    bus = int(os.environ.get("JEAN_LOUP_I2C_BUS", DEFAULT_I2C_BUS))
    with I2CDevice(bus, I2C_ADDRESS) as device:
        yield PiSugar3(device)
