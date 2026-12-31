from pathlib import Path


def qemu_command(u_boot_file_path: Path, disk_file_path: Path, website_port: int | None = None) -> list[str]:
    """Return the command of a machine whose serial console is the terminal.

    It has the same CPU, number of cores and memory as the Raspberry Pi Zero 2 W. The website of the application can be
    opened from this computer, with the given port.
    """
    website = "" if website_port is None else f",hostfwd=tcp:127.0.0.1:{website_port}-:80"
    return [
        "qemu-system-aarch64",
        *("-machine", "virt"),
        *("-cpu", "cortex-a53"),
        *("-smp", "4"),
        *("-m", "512M"),
        *("-bios", str(u_boot_file_path)),
        *("-device", "sbsa-gwdt"),
        *("-action", "watchdog=reset"),
        # What is removed in the machine is also removed from the disk, so that it stays small
        *("-drive", f"if=virtio,format=qcow2,file={disk_file_path},discard=unmap,detect-zeroes=unmap"),
        *("-device", "virtio-gpu-pci"),
        *("-nic", f"user,model=virtio-net-pci{website}"),
        "-nographic",
    ]
