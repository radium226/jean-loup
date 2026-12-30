from pathlib import Path

from radium226.jean_loup.system_builder.machine import qemu_command


def test_qemu_command_uses_the_bootloader_and_the_disk() -> None:
    command = qemu_command(Path("/build/u-boot.bin"), Path("/build/disk.qcow2"))
    assert command[0] == "qemu-system-aarch64"
    assert command[command.index("-bios") + 1] == "/build/u-boot.bin"
    drive = command[command.index("-drive") + 1]
    assert "file=/build/disk.qcow2" in drive.split(",")


def test_qemu_command_resets_the_machine_with_the_watchdog() -> None:
    command = qemu_command(Path("u-boot.bin"), Path("disk.qcow2"))
    assert "sbsa-gwdt" in command
    assert command[command.index("-action") + 1] == "watchdog=reset"
