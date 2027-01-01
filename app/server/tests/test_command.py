import re
from importlib import import_module
from pathlib import Path

import pytest

from radium226.jean_loup.app.command.services import SERVICES

UNITS_FOLDER_PATH = Path(__file__).parents[1] / "systemd"


@pytest.mark.parametrize("unit_path", sorted(UNITS_FOLDER_PATH.glob("*.service")), ids=lambda path: path.name)
def test_systemd_runs_commands_which_exist(unit_path: Path) -> None:
    exec_start = re.search(r"^ExecStart=/usr/bin/jean-loup (\S+)$", unit_path.read_text(), re.MULTILINE)
    assert exec_start
    assert exec_start[1] in SERVICES
    assert callable(import_module(f"radium226.jean_loup.app.{exec_start[1].replace('-', '_')}.main").main)
