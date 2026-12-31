"""The settings partition, which can be changed without building the image again."""

import json
from pathlib import Path

from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.image.partitions import read_partitions
from radium226.jean_loup.system_builder.locks import exclusive_lock
from radium226.jean_loup.system_builder.shell import BuildError, capture, log, run

SETTINGS_PARTITION_NAME = "settings"
SETTINGS_FILE_NAME = "settings.json"


def write_settings(build_folder: BuildFolder, settings_file_path: Path) -> None:
    """Write the settings in the image which is already built.

    The disk of the machine also sees them: it only contains what is different from the image, and the machine never
    writes on this partition.
    """
    check_settings(settings_file_path)
    image_file_path = build_folder.image_file_path
    with exclusive_lock(build_folder.lock_file_path(Step.IMAGE)):
        if not image_file_path.exists():
            raise BuildError("The system is not built!")
        _check_not_running(image_file_path)

        log("Writing the settings...")
        partitions = {partition.name: partition for partition in read_partitions(image_file_path)}
        offset = partitions[SETTINGS_PARTITION_NAME].start
        run("mcopy", "-o", "-i", f"{image_file_path}@@{offset}", settings_file_path, f"::/{SETTINGS_FILE_NAME}")


def check_settings(settings_file_path: Path) -> None:
    """Only check the format: the application knows what the settings mean."""
    if not settings_file_path.exists():
        raise BuildError(f"{settings_file_path} doesn't exist: copy settings.example.json, then change it!")
    try:
        json.loads(settings_file_path.read_text())
    except ValueError as error:
        raise BuildError(f"{settings_file_path} is not valid: {error}") from error


def _check_not_running(image_file_path: Path) -> None:
    """QEMU locks the image of its machine, so nobody else can open it to write."""
    try:
        capture("qemu-io", "-f", "raw", "-c", "quit", image_file_path)
    except BuildError as error:
        raise BuildError("The image is used by a machine: stop it first!") from error
