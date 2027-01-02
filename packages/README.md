# Packages

The packages which Arch Linux ARM doesn't have, or not in the right version. They are installed in the image by [`system`](../system/).

* [`libcamera-rpi`](./libcamera-rpi/PKGBUILD): the library which drives the camera, with the changes of Raspberry Pi
* [`rpicam-apps`](./rpicam-apps/PKGBUILD): the programs which take pictures, like `rpicam-still`
* [`ffmpeg-small`](./ffmpeg-small/PKGBUILD): `ffmpeg`, which can only make the video of the time-lapse. The one of Arch Linux ARM needs about 140 other packages, so 500 MB more in each slot
* [`u-boot`](./u-boot/PKGBUILD): the first program which runs in QEMU, and the one that the firmware starts on the Raspberry Pi. It starts the watchdog. Each [machine](../system/README.md#machines) has its own one
* [`efibootguard`](./efibootguard/PKGBUILD): the bootloader which chooses the slot, and its tools (`bg_setenv` and `bg_printenv`)
* [`pisugar-programmer`](./pisugar-programmer/PKGBUILD): the official program which writes the firmware of the PiSugar, already compiled
* [`pisugar-firmware`](./pisugar-firmware/PKGBUILD): this firmware. It's never written by a package: see [`app`](../app/README.md#firmware-of-the-pisugar)
* [`jean-loup`](./jean-loup/PKGBUILD): the application, whose code is in [`app`](../app/). `mise //app:build` creates the archive that its `PKGBUILD` uses

The bootloaders are installed like any other package. Then the build of the image copies their files where they are needed: see [`system`](../system/README.md#builder).

```bash
mise run build # Builds all of them, in build/repository
mise run build:rpicam-apps # Only builds this one, and what it needs
mise run clean # Removes build/
```

A package is only built again when its folder, the packages it needs or the code which builds packages have changed. A new version of a library of Arch Linux ARM is not seen as a change: see [below](#when-a-library-changes).

The [cache](../system/README.md#cache) and the [requirements](../system/README.md#requirements) are the same as the ones of the system. There is one more package, which is optional: `distcc`.

## How they are built

The code is in the [builder](../system/README.md#builder) of the system. For each package:

1. It starts from a clean ARM system, which only contains `base-devel` and `distcc`. Thanks to overlayfs, it's not copied, and what the package changes there is only for itself
2. It installs the dependencies of the `PKGBUILD` there
3. It downloads the sources, or takes them from the cache, and checks their checksums
4. It runs `makepkg` as a normal user, with the [ARM emulation](../system/README.md#arm-emulation)
5. It adds the result to `build/repository`

The compiler is the slowest program to emulate. So `distcc` gives the files to the cross-compiler of the host, and only the preprocessor and the linker are emulated. There is nothing to configure: the server is started for each build, only listens on the machine itself, and only runs the cross-compiler.

| On a laptop with 8 cores | With `distcc` | Emulation only |
| --- | --- | --- |
| `libcamera-rpi` | 5 min 15 s | 18 min 57 s |
| `rpicam-apps` | 2 min 1 s | 6 min 5 s |
| `ffmpeg-small` | 5 min 41 s | not measured |
| `u-boot` | 7 min 16 s | 12 min 4 s |
| `efibootguard` | 2 min 41 s | 2 min 46 s |

It's only the time of `makepkg`: the dependencies take a bit more time for each package.

The bootloaders are much slower than with a cross-compiler on the host (about 40 seconds each): `distcc` can't help with their `configure` and their scripts, which start thousands of small programs. But they rarely change, and there is only one way to build everything.

The packages which don't need each other are built at the same time. Everything, from a clean worktree to the image, takes about 17 minutes.

Without `distcc`, or if both compilers don't have the same major version, everything is compiled with the emulation. To force it:

```bash
uv run --project ../system/builder jean-loup-system-builder build-package ./rpicam-apps --distcc no
```

## Which libcamera?

Arch Linux ARM has its own libcamera, but `rpicam-apps` 1.15.0 can't be compiled with it: it needs libcamera 0.8, and Arch Linux ARM has the 0.7.2 (in December 2026).

So `libcamera-rpi` is the fork of Raspberry Pi, for which `rpicam-apps` is written. For the Raspberry Pi Zero 2 W and the Camera Module 2, it also has other settings for the white balance, and can use fewer buffers, so less memory.

It's only built for this hardware (`rpi/vc4`), and with a virtual camera for the tests. The Raspberry Pi 5 would need `rpi/pisp`.

When Arch Linux ARM has libcamera 0.8 or later, it may be enough: try to replace `libcamera-rpi` with `libcamera-ipa` in the dependencies of `rpicam-apps`.

## Why are there patches?

The tests take a picture with `rpicam-still`, and QEMU has no camera, so they use the virtual one of libcamera. Two small `virtual-camera.patch` files make them work together. They don't change anything for the real camera:

* In `rpicam-apps`: don't expect that every camera has raw modes and a crop area. They are only more checks
* In `libcamera-rpi`: accept pictures whose planes are not separated, like the other cameras. It's only in the code of the virtual camera

`u-boot` has another one, `sd-card-watchdog.patch`: without it, the watchdog resets the Raspberry Pi of QEMU while its kernel is read.

When a patch can't be applied anymore after an upgrade, adapt it, or remove it if the new version works without it. If it becomes too big, remove both `virtual-camera.patch` files and `test_picture_of_a_virtual_camera`: only this test needs them.

## Add a package

1. Create a folder with the name of the package, and its `PKGBUILD`. Its sources which are downloaded need a real `sha256sums`: `SKIP` is refused
2. Copy a task of [`mise/tasks/build`](./mise/tasks/build/), and change the names. If the package needs another one of this folder, add it to `depends` and its `.ready` file to `sources`
3. Add the task to the `depends` of [`mise/tasks/build/_default`](./mise/tasks/build/_default)
4. To install it in the image, add it to the [`packages.txt`](../system/builder/src/radium226/jean_loup/system_builder/rootfs/packages.txt) of the system

`mise //:check` checks the `PKGBUILD` files with shellcheck.

In `depends`, use the names of the libraries (`libcamera.so`) when a package declares them: `makepkg` replaces them with their version (`libcamera.so=0.8-64`).

## Upgrade a package

1. Change `pkgver` and `sha256sums` in its `PKGBUILD`, and set `pkgrel` to 1. If only the way to build it has changed, increase `pkgrel` instead
2. If a [patch](#why-are-there-patches) can't be applied anymore, adapt it, and its checksum too
3. `rpicam-apps` and `libcamera-rpi` are released together: upgrade both
4. Run `mise //system:build`, then `mise //system:test`

### When a library changes

When Arch Linux ARM upgrades a library to a version which isn't compatible, pacman refuses to install our package, and the build of the system fails. Build the packages again with the new library:

```bash
mise run --force build:chroot
mise run build
```

It's the same on a machine which is already installed: pacman refuses the upgrade, so `upgrade-system` fails and the machine stays on its current slot. Our packages are only in the image, so for now it needs a new one.
