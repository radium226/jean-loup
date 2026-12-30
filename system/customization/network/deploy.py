from pyinfra.operations import files, server

files.put(
    name="Configure the wired network",
    src="network/wired.network",
    dest="/etc/systemd/network/wired.network",
    user="root",
    group="root",
    mode="644",
)

# wait-online would be a failed service when there is no network, so a good upgrade would be cancelled
server.shell(
    name="Enable the network, the resolution of names and the synchronization of the time",
    commands=[
        "systemctl enable systemd-networkd.service systemd-resolved.service systemd-timesyncd.service",
        "systemctl mask systemd-networkd-wait-online.service",
    ],
)
