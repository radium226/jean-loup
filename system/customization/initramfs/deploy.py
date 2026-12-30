from pyinfra.operations import files, server

files.directory(
    name="Create /etc/mkinitcpio.conf.d",
    path="/etc/mkinitcpio.conf.d",
    user="root",
    group="root",
    mode="755",
)

files.put(
    name="Configure the initramfs",
    src="initramfs/mkinitcpio.conf",
    dest="/etc/mkinitcpio.conf.d/jean-loup.conf",
    user="root",
    group="root",
    mode="644",
)

server.shell(
    name="Generate the initramfs",
    commands="mkinitcpio -P",
)
