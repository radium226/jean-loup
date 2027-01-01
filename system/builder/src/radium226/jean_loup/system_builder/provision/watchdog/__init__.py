"""Takes over the watchdog started by U-Boot, which resets the machine when it's stuck."""

from pathlib import Path

from pyinfra.api.deploy import deploy

from radium226.jean_loup.system_builder.machine_types import MachineType
from radium226.jean_loup.system_builder.provision.operations import copy_file, create_folder, write_file

FOLDER_PATH = Path(__file__).parent


@deploy("Watchdog")
def provision_watchdog(machine_type: MachineType) -> None:
    create_folder("/etc/modules-load.d")
    write_file(f"{machine_type.watchdog_module_name}\n", "/etc/modules-load.d/watchdog.conf")
    create_folder("/etc/systemd/system.conf.d")
    copy_file(FOLDER_PATH / "system.conf", "/etc/systemd/system.conf.d/watchdog.conf")
    copy_file(FOLDER_PATH / "watchdog.initcpio", "/etc/initcpio/install/watchdog")
