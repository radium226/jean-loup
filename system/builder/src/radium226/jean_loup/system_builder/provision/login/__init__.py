from pathlib import Path

from pyinfra.api.deploy import deploy

from radium226.jean_loup.system_builder.machine_types import RASPBERRY_PI, MachineType
from radium226.jean_loup.system_builder.provision.operations import copy_file, create_folder, write_file

FOLDER_PATH = Path(__file__).parent


@deploy("Login")
def provision_login(machine_type: MachineType) -> None:
    _log_in_automatically()
    if machine_type is RASPBERRY_PI:
        _add_usb_console()


def _log_in_automatically() -> None:
    """Log root in on the screen and on the serial port."""
    create_folder("/etc/credstore", mode="700")
    # getty@.service and serial-getty@.service give this credential to agetty
    write_file("root", "/etc/credstore/agetty.autologin", mode="600")


def _add_usb_console() -> None:
    """Show a serial port to the computer which is plugged to the USB port."""
    write_file("g_serial\n", "/etc/modules-load.d/usb-console.conf")
    copy_file(FOLDER_PATH / "usb-console.rules", "/etc/udev/rules.d/90-usb-console.rules")
    create_folder("/etc/systemd/system/serial-getty@ttyGS0.service.d")
    copy_file(FOLDER_PATH / "usb-console.conf", "/etc/systemd/system/serial-getty@ttyGS0.service.d/password.conf")
