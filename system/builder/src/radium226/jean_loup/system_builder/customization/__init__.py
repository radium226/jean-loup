"""Customizes the root filesystem once its packages are installed, with one package for each topic.

pyinfra calls customize_system, then runs the resulting operations in the root filesystem.
"""

from pyinfra import host
from pyinfra.api.deploy import deploy

from .base import customize_base
from .data import customize_data
from .initramfs import generate_initramfs
from .login import customize_login
from .network import customize_network
from .upgrade import customize_upgrade
from .watchdog import customize_watchdog


@deploy("System")
def customize_system() -> None:
    customize_base()
    customize_watchdog()
    customize_data()
    customize_network()
    customize_login()
    customize_upgrade(host.data.bg_setenv_file_path)
    # Always the last one, because the initramfs contains files of the other topics
    generate_initramfs()
