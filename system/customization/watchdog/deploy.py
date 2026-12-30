from pyinfra.operations import files

for path in ["/etc/modprobe.d", "/etc/systemd/system.conf.d"]:
    files.directory(
        name=f"Create {path}",
        path=path,
        user="root",
        group="root",
        mode="755",
    )

# Take over the watchdog started by U-Boot
for src, dest in {
    "modprobe.conf": "/etc/modprobe.d/watchdog.conf",
    "system.conf": "/etc/systemd/system.conf.d/watchdog.conf",
    "watchdog.initcpio": "/etc/initcpio/install/watchdog",
}.items():
    files.put(
        name=f"Write {dest}",
        src=f"watchdog/{src}",
        dest=dest,
        user="root",
        group="root",
        mode="644",
    )
