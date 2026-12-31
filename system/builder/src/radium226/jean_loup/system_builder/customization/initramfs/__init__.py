from pathlib import Path

from pyinfra.api.deploy import deploy
from pyinfra.operations import server

from radium226.jean_loup.system_builder.customization.operations import copy_file, create_folder

FOLDER_PATH = Path(__file__).parent


@deploy("Initramfs")
def generate_initramfs() -> None:
    create_folder("/etc/mkinitcpio.conf.d")
    copy_file(FOLDER_PATH / "mkinitcpio.conf", "/etc/mkinitcpio.conf.d/jean-loup.conf")
    copy_file(FOLDER_PATH / "light-udev.initcpio", "/etc/initcpio/install/light-udev")
    copy_file(FOLDER_PATH / "light-udev.conf", "/etc/initcpio/light-udev.conf")
    server.shell(name="Generate the initramfs", commands="mkinitcpio -P")
