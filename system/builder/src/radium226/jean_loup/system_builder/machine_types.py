"""The machines which can run the system. Everything which differs between them is here, except how QEMU starts them."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MachineType:
    name: str
    kernel_package_name: str
    # What the package of the kernel installs in /boot
    kernel_file_name: str
    watchdog_module_name: str
    # Only for this machine, in addition to the kernel
    other_package_names: tuple[str, ...] = ()
    # What the kernel needs to find the disk and the screen, when it's not built in
    initramfs_module_names: tuple[str, ...] = ()
    # Also installed in /boot by the package of the kernel. Without any, the one of QEMU is used.
    device_tree_file_name: str | None = None
    device_tree_overlay_names: tuple[str, ...] = ()
    # Also in /boot. They start U-Boot. Without any, QEMU does it by itself.
    firmware_file_names: tuple[str, ...] = ()

    @property
    def u_boot_path(self) -> str:
        """Where our package installs it, in the root filesystem."""
        return f"usr/lib/u-boot/{self.name}/u-boot.bin"


QEMU = MachineType(
    name="qemu",
    kernel_package_name="linux-aarch64",
    kernel_file_name="Image",
    watchdog_module_name="sbsa_gwdt",
    initramfs_module_names=("virtio_blk", "virtio_pci", "virtio_gpu"),
)

RASPBERRY_PI = MachineType(
    name="raspberry-pi",
    kernel_package_name="linux-rpi",
    kernel_file_name="kernel8.img",
    watchdog_module_name="bcm2835_wdt",
    other_package_names=("firmware-raspberrypi",),  # What the Wi-Fi chip runs
    device_tree_file_name="bcm2710-rpi-zero-2-w.dtb",
    device_tree_overlay_names=(
        "disable-bt",  # Gives its serial port (ttyAMA0) to the console
        "imx219",  # The camera
        "dwc2",  # The USB driver which can also be a device, and not only a host
    ),
    firmware_file_names=("bootcode.bin", "start.elf", "fixup.dat"),
)

MACHINE_TYPES = {machine_type.name: machine_type for machine_type in (QEMU, RASPBERRY_PI)}
