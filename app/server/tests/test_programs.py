import re
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from click.testing import CliRunner

UNIT_PATHS = sorted((Path(__file__).parents[1] / "systemd").glob("*.service"))


@pytest.mark.parametrize("unit_path", UNIT_PATHS, ids=lambda path: path.stem)
def test_each_service_has_its_program(unit_path: Path) -> None:
    started_programs = re.findall(r"^ExecStart=(.*)$", unit_path.read_text(), re.MULTILINE)
    assert started_programs == [f"/usr/lib/jean-loup/{unit_path.stem.removeprefix('jean-loup-')}"]
    (program,) = entry_points(group="console_scripts", name=unit_path.stem)
    assert CliRunner().invoke(program.load(), ["--help"]).exit_code == 0
