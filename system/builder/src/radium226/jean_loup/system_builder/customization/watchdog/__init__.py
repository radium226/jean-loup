"""Takes over the watchdog started by U-Boot, which resets the machine when it's stuck."""

from pathlib import Path

from pyinfra.api.deploy import deploy

from radium226.jean_loup.system_builder.customization.operations import copy_file, create_folder

FOLDER_PATH = Path(__file__).parent


@deploy("Watchdog")
def customize_watchdog() -> None:
    create_folder("/etc/modprobe.d")
    copy_file(FOLDER_PATH / "modprobe.conf", "/etc/modprobe.d/watchdog.conf")
    create_folder("/etc/systemd/system.conf.d")
    copy_file(FOLDER_PATH / "system.conf", "/etc/systemd/system.conf.d/watchdog.conf")
    copy_file(FOLDER_PATH / "watchdog.initcpio", "/etc/initcpio/install/watchdog")
