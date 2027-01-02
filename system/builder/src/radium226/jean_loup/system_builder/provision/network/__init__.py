from pathlib import Path

from pyinfra.api.deploy import deploy
from pyinfra.operations import server

from radium226.jean_loup.system_builder.provision.operations import copy_file, create_folder

FOLDER_PATH = Path(__file__).parent


@deploy("Network")
def provision_network() -> None:
    copy_file(FOLDER_PATH / "wired.network", "/etc/systemd/network/wired.network")
    copy_file(FOLDER_PATH / "wifi.conf", "/etc/modprobe.d/wifi.conf")
    create_folder("/etc/systemd/resolved.conf.d")
    copy_file(FOLDER_PATH / "resolved.conf", "/etc/systemd/resolved.conf.d/mdns.conf")

    server.shell(
        name="Enable the network, the resolution of names and the synchronization of the time",
        commands=[
            "systemctl enable systemd-networkd.service systemd-resolved.service systemd-timesyncd.service",
            # It would be a failed service when there is no network, so a good upgrade would be cancelled
            "systemctl mask systemd-networkd-wait-online.service",
        ],
    )
