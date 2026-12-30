from pyinfra.operations import files, server

for src, dest, mode in [
    # Compiled by build:efibootguard
    ("../build/bootloaders/efibootguard/output/bg_setenv", "/usr/local/bin/bg_setenv", "755"),
    ("upgrade/bin/upgrade-system", "/usr/local/bin/upgrade-system", "755"),
    # Confirm the new slot, or go back to the old one
    ("upgrade/bin/confirm-upgrade", "/usr/local/lib/jean-loup/confirm-upgrade", "755"),
    ("upgrade/confirm-upgrade.service", "/etc/systemd/system/confirm-upgrade.service", "644"),
    # Same thing when the boot is stuck in the initramfs
    ("upgrade/initramfs-timeout.service", "/etc/systemd/system/initramfs-timeout.service", "644"),
    ("upgrade/initramfs-timeout.initcpio", "/etc/initcpio/install/initramfs-timeout", "644"),
]:
    files.put(
        name=f"Write {dest}",
        src=src,
        dest=dest,
        user="root",
        group="root",
        mode=mode,
    )

files.link(
    name="Create bg_printenv, which is the same program",
    path="/usr/local/bin/bg_printenv",
    target="bg_setenv",
)

# Each machine generates its own keyring, because it contains a private key
files.link(
    name="Keep the keyring of pacman in /data",
    path="/etc/pacman.d/gnupg",
    target="/data/system/pacman/gnupg",
)

server.shell(
    name="Enable the confirmation of the upgrades",
    commands="systemctl enable confirm-upgrade.service",
)
