"""Configures the root filesystem once its packages are installed, with one package for each topic.

pyinfra calls provision_system, then runs the resulting operations in the root filesystem.
"""

from pyinfra.api.deploy import deploy

from .base import provision_base
from .data import provision_data
from .initramfs import generate_initramfs
from .login import provision_login
from .network import provision_network
from .packages import provision_packages
from .upgrade import provision_upgrade
from .watchdog import provision_watchdog


@deploy("System")
def provision_system() -> None:
    provision_base()
    provision_packages()
    provision_watchdog()
    provision_data()
    provision_network()
    provision_login()
    provision_upgrade()
    # Always the last one, because the initramfs contains files of the other topics
    generate_initramfs()
