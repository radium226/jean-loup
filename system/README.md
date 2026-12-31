# System

Builds the disk image of the Arch Linux ARM (aarch64) system which will contain the application. For now, it only boots in QEMU.

```bash
mise run build # Creates build/system.img, without sudo
mise run start # Boots it on the serial console (Ctrl-A X to quit)
mise run test # Boots it, upgrades it and breaks it in QEMU
mise run clean # Removes build/
```

There are two Python projects:

* [`builder`](./builder/) builds the image and starts it: see [its organization](#builder)
* [`tests`](./tests/) contains the tests in QEMU, and uses the builder to start the machines

The slowest part is the root filesystem, because its ARM programs are emulated. `build` is made of several tasks, and each of them only runs again when its files have changed. They only call the builder, which can also be used directly (`uv run --project builder jean-loup-system-builder --help`):

* `build:u-boot` and `build:efibootguard`: the bootloaders, which are cross-compiled on the host
* `build:rootfs`: the packages and their customization. It also needs [our own packages](../packages/), which are built first
* `build:image`: the disk image

A new version of a package is not seen as a change. To upgrade the packages: `mise run --force build:rootfs`, then `mise run build`.

## Cache

The packages and the sources of the bootloaders are kept outside of `build/`, so `clean` doesn't remove them. By default, they are in `.cache` at the root of the repository.

To use another folder, set its absolute path in `mise.local.toml`, which is not committed:

```toml
[env]
CACHE_FOLDER_PATH = "/path/to/cache"
```

mise also reads this file from the parent folders. So, when it's next to the worktrees, all of them share the same cache.

The signatures of the packages and the checksums of the sources are always checked, even when they come from the cache. Several builds can use it at the same time.

`mise run build --cache=no` ignores the cache and downloads them again, in `build/no-cache`. mise then warns that some outputs have not been generated: this is how these tasks are never skipped.

## Login

`root` is logged in automatically on the consoles: the screen and the serial port. Its password is `root`. There is a network, but no SSH: both have to change before there is any remote access.

`start` keeps its changes in `build/disk.qcow2`, until the image is built again. The size of its disk is set with `DISK_SIZE` (`8G` by default), and its arguments are given to QEMU.

## Requirements

uv is installed by mise. It then installs the Python dependencies, like pyinfra and pytest, with the versions of the `uv.lock` files. When a dependency of the builder changes, run `uv lock` in both `builder` and `tests`, which depends on it.

The other tools depend on the host. On Arch Linux, the following packages are needed:

* For the image: `dosfstools` `e2fsprogs` `mtools` `qemu-img` `qemu-system-aarch64` `qemu-user-static` `qemu-user-static-binfmt`
* For the bootloaders: `aarch64-linux-gnu-gcc` `autoconf-archive` `base-devel` `bc` `pciutils` `python` `python-pyelftools` `python-setuptools` `swig`
* For [our own packages](../packages/), optional: `distcc`, which makes their build about 3 times faster

### Without root

The files of the system belong to several users, so the build has to be `root`. But it's only `root` in a [user namespace](https://man.archlinux.org/man/user_namespaces.7): outside, its files belong to you and to users which don't exist on the host.

These users have to be reserved for you, in `/etc/subuid` and in `/etc/subgid`. Arch Linux does it when a user is created. To check it, both commands must show a line which ends with `65536`:

```bash
grep "^$USER:" /etc/subuid
grep "^$USER:" /etc/subgid
```

If there is none: `sudo usermod --add-subuids 100000-165535 --add-subgids 100000-165535 $USER`.

A namespace can't do everything:

* `pacstrap` can't be used there, because it mounts its own `/dev` and `/sys`. The builder runs `pacman` directly, and the system uses some devices and the `/sys` of the host
* `rm -rf build` doesn't work outside of the namespace. Use `mise run clean`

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

## Builder

[`builder`](./builder/) is a command line, `jean-loup-system-builder`. Each part of [its package](./builder/src/radium226/jean_loup/system_builder/) has its own code, with the files it needs next to it:

* `cli`: the commands. They only read the arguments, and call the other packages
* `bootloaders`: compiles U-Boot and EFI Boot Guard, and configures the slots
* `packages`: builds [our own packages](../packages/)
* `rootfs`: installs the packages of `packages.txt`
* `customization`: customizes them, see [below](#customization)
* `image`: puts everything in the partitions of `partitions.sfdisk`
* `machine`: the disk and the QEMU command of the machine, for `start` and for the tests

What is next to these packages is shared by the steps of the build:

* `arch_linux`: installs packages in a folder with pacman, and lets their programs run there
* `shell`: runs the other programs, logs them, and stops the build when one of them fails
* `build_folder`: where each step writes its outputs, and finds the ones of the others
* `download_cache`: downloads the sources, and checks them
* `locks`: lets several builds run at the same time
* `namespace` and `mounts`: what is needed to work without `root`
* `slots`: the slots A and B

So a change in one of these modules builds the bootloaders, the root filesystem and the image again (or our packages and what follows for `arch_linux`), but a change in `machine` or in `cli` builds nothing. The sources of each step are at the top of its [mise task](./mise/tasks/build/).

`mise //:check` runs ruff, ty, and the tests of the builder, which are fast and don't start QEMU.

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

Only the packages are upgraded: the files of the [customization](#customization) need a new image. When a package has a new version of a file which was changed, `upgrade-system` shows the name of its `.pacnew` file.

The keyring of pacman is in `/data`. Each machine generates its own during its first upgrade, because it contains a private key.

## Tests

`mise run test` runs the [pytest](https://docs.pytest.org/) tests of [`tests`](./tests/). Each test starts its own machine in QEMU, on a disk which only contains what is different from `build/system.img`, and controls it with its serial console. The disk of `start` is not used.

The camera is only tested without any real one: `rpicam-still` has to start and to find none, then to take a picture with the virtual camera of libcamera (thanks to [two small patches](../packages/README.md#why-are-there-patches)). The code of the real camera can only be tested on a Raspberry Pi.

They need the network, because they really upgrade packages, and they are slow because the machines are emulated. The arguments are given to pytest:

```bash
mise run test -k power_cut # Only some of the tests
PROCESS_COUNT=1 mise run test # One machine at a time, instead of 3
```

When a test fails, its disk and the output of its console are kept in `/tmp/pytest-of-$USER`.

## Customization

The packages come from Arch Linux ARM, and from the repository of [`packages`](../packages/). Only this one accepts packages which aren't signed, and the machine doesn't know it.

Once they are installed, [pyinfra](https://pyinfra.com/) customizes the result through a chroot. It calls the `customize_system` function of [`customization`](./builder/src/radium226/jean_loup/system_builder/customization/), which contains one package per topic:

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
* It runs `chroot` and not `arch-chroot`, so the builder mounts what the programs need: `/proc`, `/sys`, `/dev`, `/run` and `/tmp`, and the `/etc/resolv.conf` of the host to resolve names
* Files are copied from the host, not from the chroot. So never write to a path which is an absolute symbolic link in the ARM system: the file of the host would be replaced

## Data

The system is mounted read-only with an overlay in memory, so only what is written in `/data` is kept after a reboot:

* `/data/app` is for the application
* `/data/system/journal` contains the logs
* `/data/system/machine-id` is generated by the first boot
* `/data/system/pacman` contains the keyring of pacman
