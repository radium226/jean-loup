"""Configures the root filesystem once its packages are installed, with one package for each topic.

pyinfra calls provision_system, then runs the resulting operations in the root filesystem.
"""

from pyinfra import host
from pyinfra.api.deploy import deploy

from radium226.jean_loup.system_builder.machine_types import MACHINE_TYPES

from .base import provision_base
from .data import provision_data
from .initramfs import generate_initramfs
from .login import provision_login
from .network import provision_network
from .packages import provision_packages
from .ssh import provision_ssh
from .upgrade import provision_upgrade
from .watchdog import provision_watchdog


@deploy("System")
def provision_system() -> None:
    machine_type = MACHINE_TYPES[host.data.machine_type]
    provision_base()
    provision_packages()
    provision_watchdog(machine_type)
    provision_data()
    provision_network()
    provision_login(machine_type)
    provision_ssh()
    provision_upgrade(machine_type)
    # Always the last one, because the initramfs contains files of the other topics
    generate_initramfs(machine_type)
