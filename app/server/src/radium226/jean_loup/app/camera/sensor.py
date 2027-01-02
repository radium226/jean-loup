"""Knows whether the camera is connected, and lets it be plugged while the machine is on.

Linux only looks for it when it starts. When the sensor didn't answer, its driver has to be told to try again.
"""

import logging
import time
from pathlib import Path
from threading import Lock

logger = logging.getLogger(__name__)

I2C_BUS_FOLDER_PATH = Path("/sys/bus/i2c")
NAME = "imx219"  # The one of config.txt: the Camera Module 2

# In seconds. Linux writes a line in its logs each time the sensor doesn't answer
RETRY_DELAY = 2


class Sensor:
    def __init__(self, bus_folder_path: Path = I2C_BUS_FOLDER_PATH) -> None:
        self.devices_folder_path = bus_folder_path / "devices"
        self.bind_file_path = bus_folder_path / "drivers" / NAME / "bind"
        self.next_try_at = 0.0
        # While the driver tries, Linux already shows it, even if the sensor doesn't answer in the end
        self.lock = Lock()

    @property
    def is_connected(self) -> bool:
        """Linux only gives a driver to the sensor when it has answered."""
        with self.lock:
            return any(_has_driver(device_folder_path) for device_folder_path in self._find_devices())

    def connect(self) -> bool:
        """Try again when the sensor didn't answer, and return whether it has just done it."""
        with self.lock:
            return self._connect()

    def _connect(self) -> bool:
        device_name = next((path.name for path in self._find_devices() if not _has_driver(path)), None)
        if device_name is None or time.monotonic() < self.next_try_at:
            return False
        self.next_try_at = time.monotonic() + RETRY_DELAY
        try:
            self.bind_file_path.write_text(device_name)
        except PermissionError:
            logger.exception("The driver of the camera can't be used")
            return False
        except OSError:
            return False  # It still doesn't answer
        logger.info("The camera has been plugged")
        return True

    def _find_devices(self) -> list[Path]:
        """Return the folder of the sensor, like 10-0010. There is none when the machine doesn't expect any."""
        name_file_paths = self.devices_folder_path.glob("*/name")
        return [path.parent for path in name_file_paths if path.read_text().strip() == NAME]


def _has_driver(device_folder_path: Path) -> bool:
    return (device_folder_path / "driver").exists()
