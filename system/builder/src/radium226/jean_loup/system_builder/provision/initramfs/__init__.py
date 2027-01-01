from pathlib import Path

from pyinfra.api.deploy import deploy
from pyinfra.operations import server

from radium226.jean_loup.system_builder.machine_types import MachineType
from radium226.jean_loup.system_builder.provision.operations import copy_file, create_folder, write_file

FOLDER_PATH = Path(__file__).parent


@deploy("Initramfs")
def generate_initramfs(machine_type: MachineType) -> None:
    create_folder("/etc/mkinitcpio.conf.d")
    copy_file(FOLDER_PATH / "mkinitcpio.conf", "/etc/mkinitcpio.conf.d/jean-loup.conf")
    # Read after the other one, because the files are sorted by name
    module_names = " ".join(machine_type.initramfs_module_names)
    write_file(f"MODULES+=({module_names})\n", "/etc/mkinitcpio.conf.d/machine.conf")
    copy_file(FOLDER_PATH / "light-udev.initcpio", "/etc/initcpio/install/light-udev")
    copy_file(FOLDER_PATH / "light-udev.conf", "/etc/initcpio/light-udev.conf")
    server.shell(name="Generate the initramfs", commands="mkinitcpio -P")
