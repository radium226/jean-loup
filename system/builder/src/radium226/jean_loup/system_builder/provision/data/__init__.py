"""Keeps what is written in /data: everything else is only in memory, and lost after a reboot.

The settings are also on their own partition, but the machine only reads them.
"""

from pathlib import Path

from pyinfra.api.deploy import deploy
from pyinfra.operations import files, server

from radium226.jean_loup.system_builder.provision.operations import copy_file, create_folder, write_file

FOLDER_PATH = Path(__file__).parent


@deploy("Data")
def provision_data() -> None:
    _mount_data()
    _mount_settings()
    _keep_logs()
    _keep_machine_id()


def _mount_data() -> None:
    create_folder("/data")
    copy_file(FOLDER_PATH / "fstab", "/etc/fstab")
    # Expand it on the first boot
    create_folder("/etc/repart.d")
    copy_file(FOLDER_PATH / "repart.conf", "/etc/repart.d/data.conf")


def _mount_settings() -> None:
    create_folder("/settings")
    copy_file(FOLDER_PATH / "settings.service", "/etc/systemd/system/settings.service")
    server.shell(name="Mount the settings", commands="systemctl enable settings.service")


def _keep_logs() -> None:
    # Its owner and its group are the ones of the package
    files.directory(name="Create the mount point of the logs", path="/var/log/journal", mode="755")
    create_folder("/etc/systemd/journald.conf.d")
    copy_file(FOLDER_PATH / "journald.conf", "/etc/systemd/journald.conf.d/persistent.conf")


def _keep_machine_id() -> None:
    create_folder("/usr/local/lib/jean-loup")
    copy_file(
        FOLDER_PATH / "persistent-machine-id",
        "/usr/local/lib/jean-loup/persistent-machine-id",
        mode="755",
    )
    copy_file(
        FOLDER_PATH / "persistent-machine-id.service",
        "/etc/systemd/system/persistent-machine-id.service",
    )
    copy_file(
        FOLDER_PATH / "persistent-machine-id.initcpio",
        "/etc/initcpio/install/persistent-machine-id",
    )
    # The one of the image must not be used by all the machines
    write_file("uninitialized\n", "/etc/machine-id", mode="444")
