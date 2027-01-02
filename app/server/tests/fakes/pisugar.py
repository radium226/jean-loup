"""The real service, but its PiSugar is a file with the values of the registers.

It doesn't respond when the file doesn't exist.
"""

import json
import sys
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from radium226.jean_loup.app import pisugar
from radium226.jean_loup.app.common.varlink import serve
from radium226.jean_loup.app.pisugar.pisugar3 import PLUGGED_IN, WRITE_ALLOWED, PiSugar3, Register
from radium226.jean_loup.app.pisugar.service import SERVICE_NAME, PiSugarService

FIRMWARE_VERSION = "v1.3.4"


class FakeDevice:
    """Like the real one, it ignores what is written when it's not allowed."""

    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path

    def read(self, register: int) -> int:
        return self._load().get(str(int(register)), 0)

    def write(self, register: int, value: int) -> None:
        values = self._load()
        if register == Register.WRITE_PROTECTION or values.get(str(int(Register.WRITE_PROTECTION))) == WRITE_ALLOWED:
            values[str(int(register))] = value
            part_file_path = self.file_path.with_suffix(".part")
            part_file_path.write_text(json.dumps(values))
            part_file_path.replace(self.file_path)

    def _load(self) -> dict[str, int]:
        return json.loads(self.file_path.read_text())


def create_fake_pisugar(folder_path: Path, battery_percentage: int = 87) -> PiSugar3:
    file_path = folder_path / "registers.json"
    version = {Register.FIRMWARE_VERSION + index: ord(character) for index, character in enumerate(FIRMWARE_VERSION)}
    registers = {Register.CONTROL: PLUGGED_IN, Register.BATTERY_PERCENTAGE: battery_percentage, **version}
    file_path.write_text(json.dumps({str(int(register)): value for register, value in registers.items()}))
    fake_pisugar = PiSugar3(FakeDevice(file_path))
    fake_pisugar.write_clock(datetime.now(UTC))
    return fake_pisugar


if __name__ == "__main__":

    @contextmanager
    def connect() -> Generator[PiSugar3]:
        yield PiSugar3(FakeDevice(Path(sys.argv[1]) / "registers.json"))

    serve(SERVICE_NAME, Path(str(pisugar.__file__)).parent, PiSugarService(connect))
