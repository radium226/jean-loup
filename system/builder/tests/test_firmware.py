from pathlib import Path

from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.image.firmware import CONFIG_FILE_PATH, firmware_files
from radium226.jean_loup.system_builder.machine_types import QEMU, RASPBERRY_PI

BUILD_FOLDER = BuildFolder(Path("/build"))


def test_the_firmware_starts_u_boot() -> None:
    config_lines = CONFIG_FILE_PATH.read_text().splitlines()
    assert "kernel=u-boot.bin" in config_lines
    assert "u-boot.bin" in firmware_files(RASPBERRY_PI, BUILD_FOLDER)


def test_the_firmware_and_qemu_use_the_same_overlays() -> None:
    names = [
        line.removeprefix("dtoverlay=").partition(",")[0]
        for line in CONFIG_FILE_PATH.read_text().splitlines()
        if line.startswith("dtoverlay=")
    ]
    # QEMU doesn't simulate the graphics card
    assert set(names) - {"vc4-kms-v3d"} == set(RASPBERRY_PI.device_tree_overlay_names)


def test_the_machine_of_the_tests_has_no_firmware() -> None:
    assert firmware_files(QEMU, BUILD_FOLDER) == {}
