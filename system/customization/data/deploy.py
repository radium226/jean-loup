from io import StringIO

from pyinfra.operations import files

for path in [
    "/data",
    "/etc/repart.d",
    "/etc/systemd/journald.conf.d",
    "/usr/local/lib/jean-loup",
]:
    files.directory(
        name=f"Create {path}",
        path=path,
        user="root",
        group="root",
        mode="755",
    )

# Its owner and its group are the ones of the package
files.directory(
    name="Create the mount point of the logs",
    path="/var/log/journal",
    mode="755",
)

for src, dest, mode in [
    # Mount /data and expand it on the first boot
    ("fstab", "/etc/fstab", "644"),
    ("repart.conf", "/etc/repart.d/data.conf", "644"),
    # Keep the logs
    ("journald.conf", "/etc/systemd/journald.conf.d/persistent.conf", "644"),
    # Keep the machine ID
    ("persistent-machine-id", "/usr/local/lib/jean-loup/persistent-machine-id", "755"),
    ("persistent-machine-id.service", "/etc/systemd/system/persistent-machine-id.service", "644"),
    ("persistent-machine-id.initcpio", "/etc/initcpio/install/persistent-machine-id", "644"),
]:
    files.put(
        name=f"Write {dest}",
        src=f"data/{src}",
        dest=dest,
        user="root",
        group="root",
        mode=mode,
    )

files.put(
    name="Remove the machine ID of the image",
    src=StringIO("uninitialized\n"),
    dest="/etc/machine-id",
    user="root",
    group="root",
    mode="444",
)
