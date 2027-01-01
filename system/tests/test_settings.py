import json
from pathlib import Path

import pytest

from conftest import StartMachine
from machine import BUILD_FOLDER
from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.image import write_settings
from radium226.jean_loup.system_builder.shell import BuildError, run


def test_the_machine_reads_the_settings_written_in_its_image(tmp_path: Path, start_machine: StartMachine) -> None:
    # Another image, because the other tests use the one of the build
    build_folder = BuildFolder(tmp_path / "build")
    build_folder.path.mkdir()
    for file_path in BUILD_FOLDER.path.iterdir():
        if file_path.is_file() and file_path != BUILD_FOLDER.disk_file_path:
            run("cp", "--sparse=always", file_path, build_folder.path)
    settings_file_path = tmp_path / "settings.json"

    settings_file_path.write_text('{"name": "first"}')
    write_settings(build_folder, settings_file_path)
    machine = start_machine(build_folder=build_folder)
    machine.wait_for_login()
    assert json.loads(machine.run("cat /settings/settings.json")) == {"name": "first"}
    machine.run("! touch /settings/settings.json")

    # Not while the machine is running
    settings_file_path.write_text('{"name": "second"}')
    with pytest.raises(BuildError, match="stop it first"):
        write_settings(build_folder, settings_file_path)
    machine.power_off()

    # Its disk already exists, but it still sees them
    write_settings(build_folder, settings_file_path)
    machine.start()
    machine.wait_for_login()
    assert json.loads(machine.run("cat /settings/settings.json")) == {"name": "second"}


def test_the_machine_boots_when_the_settings_are_damaged(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    machine.run("dd if=/dev/zero of=/dev/disk/by-partlabel/settings bs=1M count=64 conv=fsync")
    machine.power_off()

    machine.start()
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"
    machine.run("! cat /settings/settings.json")
