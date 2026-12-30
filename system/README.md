# System

Builds the disk image of the Arch Linux ARM (aarch64) system which will contain the application. For now, it only boots in QEMU.

```bash
mise run build # Creates build/system.img
mise run start # Boots it on the serial console (Ctrl-A X to quit)
mise run test # Boots it, upgrades it and breaks it in QEMU
mise run clean # Removes build/
```

The slowest part is the root filesystem, because its ARM programs are emulated. `build` is made of several tasks, and each of them only runs again when its files have changed:

* `build:u-boot` and `build:efibootguard`: the bootloaders, which are cross-compiled on the host
* `build:rootfs`: the packages and their customization
* `build:image`: the disk image

A new version of a package is not seen as a change. To upgrade the packages: `mise run --force build:rootfs`, then `mise run build`.

## Cache

The packages, the sources of the bootloaders and pyinfra are kept outside of `build/`, so `clean` doesn't remove them. By default, they are in `.cache` at the root of the repository.

To use another folder, set its absolute path in `mise.local.toml`, which is not committed:

```toml
[env]
CACHE_FOLDER_PATH = "/path/to/cache"
```

mise also reads this file from the parent folders. So, when it's next to the worktrees, all of them share the same cache.

The signatures of the packages and the checksums of the sources are always checked, even when they come from the cache. Several builds can use it at the same time.

`mise run build --cache=no` ignores the cache and downloads everything again, in `build/no-cache`. mise then warns that some outputs have not been generated: this is how these tasks are never skipped.

## Login

`root` is logged in automatically on the consoles: the screen and the serial port. Its password is `root`. There is a network, but no SSH: both have to change before there is any remote access.

`start` keeps its changes in `build/disk.qcow2`, until the image is built again. The size of its disk is set with `DISK_SIZE` (`8G` by default), and its arguments are given to QEMU.

## Requirements

jq and uv are installed by mise, with the versions of [`mise.toml`](./mise.toml). `build:rootfs` then runs pyinfra with `uvx`, and `test` does the same with pytest, in fixed versions: there is nothing to install.

The other tools depend on the host, and `build` and `clean` use `sudo`. On Arch Linux, the following packages are needed:

* For the image: `arch-install-scripts` `dosfstools` `e2fsprogs` `mtools` `qemu-img` `qemu-system-aarch64` `qemu-user-static` `qemu-user-static-binfmt`
* For the bootloaders: `aarch64-linux-gnu-gcc` `autoconf-archive` `base-devel` `bc` `pciutils` `python` `python-pyelftools` `python-setuptools` `swig`

### ARM emulation

`build:rootfs` runs ARM programs on the host: the kernel (`binfmt_misc`) gives them to `qemu-aarch64-static`. `qemu-user-static-binfmt` contains its configuration, which is loaded when the package is installed, then at each boot by `systemd-binfmt.service`. So there is normally nothing to configure.

To check it:

```bash
cat /proc/sys/fs/binfmt_misc/qemu-aarch64
```

* The first line has to be `enabled`
* `interpreter` has to be `/usr/bin/qemu-aarch64-static`: the static version, because the libraries of the host don't exist in the chroot
* `flags` has to contain `F`: the kernel opens QEMU once and for all, so it's also found from the chroot, where it's not installed

If the file doesn't exist, or after a change of the configuration: `sudo systemctl restart systemd-binfmt.service`.

If the values are different, look for a `qemu-aarch64-static.conf` in `/etc/binfmt.d`: it replaces the one of the package, which is in `/usr/lib/binfmt.d`.

## Boot

1. **U-Boot** starts the watchdog. The timeout is the one of the device tree given by QEMU: 30 seconds
2. **EFI Boot Guard** boots the slot (A or B) whose configuration has the highest revision. It has no watchdog driver for ARM, so its own timeout has to be 0
3. **systemd** takes over the watchdog, first in the initramfs and then in the system. It can't be stopped anymore (`nowayout`), so the machine is also reset if systemd itself crashes

## Upgrade

`upgrade-system` upgrades the packages of a machine which is already installed. It's started by hand, as `root`, and needs the network:

1. If there is nothing to upgrade, it stops there
2. It copies the slot which is running to the other one, without what was changed in memory since the boot
3. It runs `pacman -Syu` in this copy, then copies the kernel and the initramfs to its config partition
4. It reboots on this slot. If something inhibits the reboot (see `systemd-inhibit`), it waits for up to 5 minutes, then reboots anyway

The slot which is running is never changed. So if a step fails, or if the power is cut, it's still the one which boots.

EFI Boot Guard only tries the new slot once. `confirm-upgrade` runs at each boot, and confirms the new slot once every service is started and `/data` is mounted. The machine goes back to the old slot by itself when:

* the kernel can't be loaded, or crashes (thanks to the watchdog)
* a service has failed
* the boot is not finished after 5 minutes, including in the initramfs

To see what happened: `journalctl -t upgrade-system` and `journalctl -u confirm-upgrade`, with `-b -1` for the previous boot. `bg_printenv` shows the state of both slots.

Only the packages are upgraded: the files of [`customization`](./customization/) need a new image. When a package has a new version of a file which was changed, `upgrade-system` shows the name of its `.pacnew` file.

The keyring of pacman is in `/data`. Each machine generates its own during its first upgrade, because it contains a private key.

## Tests

`mise run test` runs the [pytest](https://docs.pytest.org/) tests of [`tests`](./tests/). Each test starts its own machine in QEMU, on a disk which only contains what is different from `build/system.img`, and controls it with its serial console. Neither `sudo` nor the disk of `start` is used.

They need the network, because they really upgrade packages, and they are slow because the machines are emulated. The arguments are given to pytest:

```bash
mise run test -k power_cut # Only some of the tests
PROCESS_COUNT=1 mise run test # One machine at a time, instead of 3
```

When a test fails, its disk and the output of its console are kept in `/tmp/pytest-of-$USER`.

## Customization

`pacstrap` installs the packages, then [pyinfra](https://pyinfra.com/) customizes the result through a chroot. [`deploy.py`](./customization/deploy.py) includes one folder per topic:

* `base`: hostname, locale, timezone, root password, and the slot (A or B) in the prompt
* `watchdog`: what makes systemd take over the watchdog
* `data`: what is kept in `/data`
* `network`: the wired network, with DHCP
* `login`: `root` is logged in automatically on the consoles
* `upgrade`: the scripts which upgrade the system
* `initramfs`: always the last one, because it contains files of the other topics

### Why pyinfra?

The programs of the ARM system are emulated, so what runs there has to be small:

* **pyinfra** only runs shell commands in the ARM system. Its own Python stays on the host, and the ARM system doesn't need any
* **Ansible**, which was used before, runs a Python program in the ARM system for each step. With the emulation, copying a small file took about 20 seconds
* **A shell script** would be as fast, but without the structure and the ready-made operations (users, blocks in a file, permissions...)

The initramfs is still generated by the ARM system, so this part is not faster.

There are some limits:

* The [chroot connector](https://docs.pyinfra.com/en/3.x/connectors/chroot.html) of pyinfra is in beta, and so is `files.block`: this is why the version is fixed
* It runs `chroot` and not `arch-chroot`, so `build:rootfs` mounts what the programs need: `/proc`, `/sys`, `/dev`, `/run` and `/tmp`, and the `/etc/resolv.conf` of the host to resolve names
* Files are copied from the host, not from the chroot. So never write to a path which is an absolute symbolic link in the ARM system: the file of the host would be replaced

## Files

* [`partitions.sfdisk`](./partitions.sfdisk): the partitions of the image
* [`packages.txt`](./packages.txt): the packages of the system
* [`customization`](./customization/): what pyinfra does to customize the system once its packages are installed
* [`tests`](./tests/): the tests of the system, in QEMU
* [`scripts`](./scripts/): what is shared by the build tasks

The system is mounted read-only with an overlay in memory, so only what is written in `/data` is kept after a reboot:

* `/data/app` is for the application
* `/data/system/journal` contains the logs
* `/data/system/machine-id` is generated by the first boot
* `/data/system/pacman` contains the keyring of pacman
