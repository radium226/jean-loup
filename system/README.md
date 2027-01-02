# System

Builds the disk image of the Arch Linux ARM (aarch64) system which contains the application, for two [machines](#machines). Both boot in QEMU, and the one of the Raspberry Pi also goes on an [SD card](#sd-card).

```bash
mise run build # Creates build/qemu/system.img, without sudo
mise run start # Boots it on the serial console (Ctrl-A X to quit)
mise run test # Boots it, upgrades it and breaks it in QEMU
mise run write-settings # Writes settings.json in build/qemu/system.img, without building it again
mise run write-sd-card /dev/sdX # Writes the image of the Raspberry Pi to an SD card
mise run clean # Removes build/
```

All of them, except `write-sd-card` and `clean`, have a `--machine=raspberry-pi` option.

There are two Python projects:

* [`builder`](./builder/) builds the image and starts it: see [its organization](#builder)
* [`tests`](./tests/) contains the tests in QEMU, and uses the builder to start the machines

## Machines

| `--machine` | `qemu` (by default) | `raspberry-pi` |
| --- | --- | --- |
| For | The tests | The Raspberry Pi Zero 2 W. It hasn't been tried there yet |
| What QEMU simulates | A generic machine (`virt`) | A Raspberry Pi 3A+ (`raspi3ap`), which has nearly the same chip |
| Kernel | `linux-aarch64`, the official one | `linux-rpi`, which has the drivers of the camera |
| Firmware of the Wi-Fi chip | None: the cards are simulated | `firmware-raspberrypi` |
| U-Boot | `qemu_arm64_defconfig` | `rpi_arm64_defconfig` |
| Watchdog | `sbsa_gwdt` | `bcm2835_wdt` |
| Device tree | The one of QEMU | The one of the Zero 2 W, which comes with the kernel |

Everything else is the same. What differs is in [`machine_types.py`](./builder/src/radium226/jean_loup/system_builder/machine_types.py), and the QEMU commands are in [`command.py`](./builder/src/radium226/jean_loup/system_builder/qemu/command.py). Each machine has its own folder in `build/`, so both images can exist at the same time.

On the real Raspberry Pi, the firmware gives the device tree to U-Boot, with the overlays of `config.txt`. QEMU has no firmware, so `build-image` applies the same overlays. It also removes [what QEMU doesn't simulate](./builder/src/radium226/jean_loup/system_builder/qemu/missing-devices.dtso), like the Wi-Fi chip.

## Layers

The slowest part is the root filesystem, because its ARM programs are emulated. So it's built in layers, and `build` only runs the tasks whose files have changed:

```
build
├── prepare-rootfs
│   ├── prepare-rootfs:install-packages
│   ├── prepare-rootfs:provision
│   └── prepare-rootfs:install-app
└── build-image
```

| Task | What it does | Time |
| --- | --- | --- |
| `prepare-rootfs:install-packages` | Installs the packages of Arch Linux ARM, [our own ones](../packages/), and the dependencies of the application | 35 s |
| `prepare-rootfs:provision` | Configures the system with pyinfra, see [below](#provision) | 1 min 05 |
| `prepare-rootfs:install-app` | Installs the [`jean-loup`](../packages/jean-loup/PKGBUILD) package | less than 1 s |
| `build-image` | Puts the layers together in the disk image, with the bootloaders and the configuration of the slots | 10 s |

So after a change, on a computer with 8 cores:

* Of the application: 40 seconds. Most of it is `makepkg`, which is emulated
* Of what is provisioned: 1 min 20
* Of the packages: 1 min 50, and up to 15 minutes when all of our own ones are also built
* Of the [settings](#settings): less than a second

Each layer is a folder of `build/<machine>/rootfs`, which only contains what is different from the ones below, thanks to [overlayfs](https://docs.kernel.org/filesystems/overlayfs.html). When a layer is built again, the ones above are too: they always start from nothing, so the result is the same as with a full build.

The initramfs takes 45 seconds of the second layer, but doesn't have its own one: it contains files of several topics of [`provision`](#provision), so it would have to be generated again after most of the changes there.

The application comes with everything it needs in its package: pyinfra knows nothing about it. Its dependencies are in its `PKGBUILD`, but they are installed by the first layer, so that the last one stays fast.

The tasks only call the builder, which can also be used directly (`uv run --project builder jean-loup-system-builder --help`).

A new version of a package is not seen as a change. To upgrade the packages: `mise run --force prepare-rootfs:install-packages`, then `mise run build`.

## Settings

What is specific to a machine, like its passwords, is in `settings.json`, which is not committed:

```bash
cp settings.example.json settings.json # Then change it
mise run write-settings # Takes less than a second
```

They have their own small FAT partition, which the machine mounts in `/settings`, read-only. So when they change, neither the root filesystem nor the image is built again. The partition can also be changed from any computer, once the image is on an SD card.

* `build` also writes them when `settings.json` exists. But a change of this file is not enough to build the image again: use `write-settings`
* `write-settings` keeps the disk of `start`, which sees the new settings at its next boot. It refuses to change the image while a machine uses it
* The builder only checks that it's valid JSON: the [application](../app/README.md#files) knows what the settings mean
* The machine boots even if the partition is damaged: `settings.service` ignores the errors, because a service which has failed would cancel an [upgrade](#upgrade)

## SD card

```bash
lsblk # To find the device of the SD card
mise run write-settings --machine=raspberry-pi # If settings.json has changed
mise run write-sd-card /dev/sdX
```

Everything on the card is erased, so the task shows its name, its size and its partitions, and asks for a confirmation. It refuses a disk which isn't removable, which is mounted or which is too small. Then it reads the card again, to check what was written. It only uses `sudo` when you can't write to the device.

Before U-Boot, the Raspberry Pi runs its own [firmware](https://www.raspberrypi.com/documentation/computers/config_txt.html), which is closed source. It needs some things that QEMU doesn't:

* Its files (`bootcode.bin`, `start.elf` and `fixup.dat`), next to U-Boot and to the device tree
* [`config.txt`](./builder/src/radium226/jean_loup/system_builder/image/config.txt), which starts U-Boot and chooses the overlays of the device tree, including the one of the camera
* An MBR, because the chip of the Zero 2 W may not know GPT: [`partitions.py`](./builder/src/radium226/jean_loup/system_builder/image/partitions.py) adds one, which only contains the first partition. Everything else uses the GPT

These files are not in a slot, so an [upgrade](#upgrade) never changes them: they need a new image.

## Cache

The packages and the sources of [our own ones](../packages/) are kept outside of `build/`, so `clean` doesn't remove them. By default, they are in `.cache` at the root of the repository.

To use another folder, set its absolute path in `mise.local.toml`, which is not committed:

```toml
[env]
CACHE_FOLDER_PATH = "/path/to/cache"
```

mise also reads this file from the parent folders. So, when it's next to the worktrees, all of them share the same cache.

The signatures of the packages and the checksums of the sources are always checked, even when they come from the cache. Several builds can use it at the same time.

`mise run build --cache=no` ignores the cache and downloads them again, in `build/no-cache`. mise then warns that some outputs have not been generated: this is how these tasks are never skipped.

## Login

`root` is logged in automatically on the consoles: the screen and the serial port. Its password is `root`. On the Raspberry Pi, there is also one on its USB port (the one named `USB`, not `PWR IN`): connect it to a computer, then open `/dev/ttyACM0` with `screen` or `picocom`. This one asks for the password.

### SSH

`ssh root@<address>` only works with the keys of the `settings.json` of the machine, and never with a password. To add yours, before `write-settings`:

```json
{
    "sshKeys": ["ssh-ed25519 AAAA... me@laptop"]
}
```

Without any key, nobody can log in. The settings page of the website shows the address of the machine, and with its hotspot it's `10.42.0.1`. The key of the machine is generated by its first boot.

Each session is in the [history](../app/README.md#history) of the application: PAM runs `notify-ssh-session`, which tells it. Nothing is written for somebody who isn't allowed to log in.


`start` keeps its changes in `build/<machine>/disk.qcow2`, until the image is built again. The size of its disk is set with `DISK_SIZE` (`8G` by default), and its arguments are given to QEMU. The website of the application is at `http://localhost:8080`, or another port with `--website-port`.

## Requirements

uv is installed by mise. It then installs the Python dependencies, like pyinfra and pytest, with the versions of the `uv.lock` files. When a dependency of the builder changes, run `uv lock` in both `builder` and `tests`, which depends on it.

The other tools depend on the host. On Arch Linux, the following packages are needed:

* For the image: `dosfstools` `dtc` `e2fsprogs` `mtools` `qemu-img` `qemu-system-aarch64` `qemu-user-static` `qemu-user-static-binfmt`
* For [our own packages](../packages/), optional: `aarch64-linux-gnu-gcc` and `distcc`, which make the build of the camera packages about 3 times faster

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

The build runs ARM programs on the host: the kernel (`binfmt_misc`) gives them to `qemu-aarch64-static`. `qemu-user-static-binfmt` contains its configuration, which is loaded when the package is installed, then at each boot by `systemd-binfmt.service`. So there is normally nothing to configure.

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
* `packages`: builds [our own packages](../packages/)
* `rootfs`: builds the [layers](#layers). The packages of the first one are in `packages.txt`
* `provision`: what pyinfra does in the second one, see [below](#provision)
* `image`: puts everything in the partitions of `partitions.sfdisk`. It takes the bootloaders from the root filesystem, where their packages are installed, and configures the slots with its `bg_setenv`. It also writes the [settings](#settings)
* `sd_card`: checks the SD card, and writes the image on it
* `qemu`: the disk and the QEMU command of the machine, for `start` and for the tests, and the device tree of the Raspberry Pi

What is next to these packages is shared by the steps of the build:

* `arch_linux`: installs packages in a folder with pacman, and lets their programs run there
* `shell`: runs the other programs, logs them, and stops the build when one of them fails
* `build_folder`: where each step writes its outputs, and finds the ones of the others
* `download_cache`: downloads the sources, and checks them
* `locks`: lets several builds run at the same time
* `namespace` and `mounts`: what is needed to work without `root`
* `slots`: the slots A and B
* `machine_types`: what differs between the [machines](#machines)

So a change in one of these modules builds all the layers and the image again (and also our packages for `arch_linux`), but a change in `cli` or in the commands of `qemu` builds nothing. The sources of each step are at the top of its [mise task](./mise/tasks/).

`mise //:check` runs ruff, ty, and the tests of the builder, which are fast and don't start QEMU.

## Boot

On the Raspberry Pi, its [firmware](#sd-card) starts U-Boot. Then, on both machines:

1. **U-Boot** starts the watchdog. The timeout is the one of the device tree given by QEMU: 30 seconds. The watchdog of the Raspberry Pi can't wait more than 15 seconds, so U-Boot keeps it happy while it loads the kernel
2. **EFI Boot Guard** boots the slot (A or B) whose configuration has the highest revision. It has no watchdog driver for ARM, so its own timeout has to be 0
3. **systemd** takes over the watchdog, first in the initramfs and then in the system. It can't be stopped anymore (`nowayout`), so the machine is also reset if systemd itself crashes

## Upgrade

`upgrade-system` upgrades the packages of a machine which is already installed. It's started by hand, as `root`, and needs the network:

1. If there is nothing to upgrade, it stops there
2. It copies the slot which is running to the other one, without what was changed in memory since the boot. Only the blocks which are used and different are written, to spare the SD card
3. It runs `pacman -Syu` in this copy, then copies the kernel and the initramfs to its boot partition
4. It reboots on this slot. If something inhibits the reboot (see `systemd-inhibit`), it waits for up to 5 minutes, then reboots anyway

The slot which is running is never changed. So if a step fails, or if the power is cut, it's still the one which boots.

EFI Boot Guard only tries the new slot once. `confirm-upgrade` runs at each boot, and confirms the new slot once every service is started and `/data` is mounted. The machine goes back to the old slot by itself when:

* the kernel can't be loaded, or crashes (thanks to the watchdog)
* a service has failed
* the boot is not finished after 5 minutes, including in the initramfs

To see what happened: `journalctl -t upgrade-system` and `journalctl -u confirm-upgrade`, with `-b -1` for the previous boot. `bg_printenv` shows the state of both slots.

With some package files as arguments, it only installs them, with the same steps but without the network. This is what `mise //app:update-inplace` does, to try a new version of the [application](../app/README.md#update-a-machine) without writing the SD card again. If the package needs another one which isn't installed yet, it fails.

Only the packages are upgraded: what is [provisioned](#provision) needs a new image. When a package has a new version of a file which was changed, `upgrade-system` shows the name of its `.pacnew` file.

The keyring of pacman is in `/data`. Each machine generates its own during its first upgrade, because it contains a private key.

## Tests

`mise run test` runs the [pytest](https://docs.pytest.org/) tests of [`tests`](./tests/). Each test starts its own machine in QEMU, on a disk which only contains what is different from `build/<machine>/system.img`, and controls it with its serial console. The disk of `start` is not used.

The camera is only tested without any real one: `rpicam-still` has to start and to find none, then to take a picture with the virtual camera of libcamera (thanks to [two small patches](../packages/README.md#why-are-there-patches)). The code of the real camera can only be tested on a Raspberry Pi.

The [application](../app/) is tested with its real services: its time-lapse over several days, its website, its Wi-Fi hotspot and its Wi-Fi client. The devices are simulated, thanks to modules of the kernel (`i2c-stub` for the PiSugar, `mac80211_hwsim` for the Wi-Fi cards) and to the files of [`simulated_devices`](./tests/simulated_devices/), which are copied to the slot B. The tests start the machine by themselves when the alarm should do it, with the date they need.

They need the network, because they really upgrade packages, and they are slow because the machines are emulated. The arguments are given to pytest:

```bash
mise run test -k power_cut # Only some of the tests
PROCESS_COUNT=1 mise run test # One machine at a time, instead of 3
mise run test --machine=raspberry-pi # With the other image
```

With `--machine=raspberry-pi`, the tests which need the PiSugar are skipped: `linux-rpi` doesn't have `i2c-stub`. Its simulated SD card is slow: an upgrade takes about 20 minutes, so run only the tests you need, with `-k` (`test_upgrade_both_slots` passes there, the other tests of the upgrades have not been tried).

When a test fails, its disk and the output of its console are kept in `/tmp/pytest-of-$USER`.

## Provision

The packages come from Arch Linux ARM, and from the repository of [`packages`](../packages/). Only this one accepts packages which aren't signed, and the machine doesn't know it.

Once they are installed, [pyinfra](https://pyinfra.com/) configures the result through a chroot. It calls the `provision_system` function of [`provision`](./builder/src/radium226/jean_loup/system_builder/provision/), which contains one package per topic:

* `packages`: what pacman never installs, see [below](#what-isnt-installed)
* `base`: hostname, locale, timezone, root password, and the slot (A or B) in the prompt
* `watchdog`: what makes systemd take over the watchdog
* `data`: what is kept in `/data`, and the mount of the [settings](#settings)
* `network`: the wired network, with DHCP, and the options of the Wi-Fi card
* `login`: `root` is logged in automatically on the consoles, and can log in on the USB port of the Raspberry Pi
* `ssh`: `root` can log in remotely with the keys of the settings
* `upgrade`: the scripts which upgrade the system
* `initramfs`: always the last one, because it contains files of the other topics

### What isn't installed

The packages contain many files which are useless on the machine. [`no_extract.py`](./builder/src/radium226/jean_loup/system_builder/rootfs/no_extract.py) lists the ones which are never installed:

* The headers and the static libraries, because nothing is compiled on the machine
* The documentation: `man`, `info` and `doc`
* The translations: the system is in English

The builder uses this list for the image, and the machine has the same one in its `/etc/pacman.conf`. So the upgrades don't bring these files back.

Some other files look useless, but have to stay:

* The `.pyc` files: the changes of the root are only in memory, so Python would compile them again after each boot
* `/usr/share/i18n`: `locale-gen` needs it when glibc is upgraded

### Why is the initramfs different?

It only has to mount the disk, so the `light-udev` hook makes it faster:

* udev only detects the disks there, instead of every device. The system then detects everything, as usual
* `hwdb.bin` is removed: it contains the names of the USB and PCI devices, which are useless for the disks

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
* `/data/system/ssh` contains the key of the machine
* `/data/system/pacman` contains the keyring of pacman
