"""A machine in QEMU, which is controlled with its serial console."""

import re
import subprocess
from pathlib import Path

import pexpect

BUILD_FOLDER_PATH = Path(__file__).parent.parent / "build"

PROMPT = "@@@ "


def create_disk(path: Path, backing_path: Path = BUILD_FOLDER_PATH / "system.img") -> Path:
    """Only contains what is different from the other disk, which is never changed."""
    backing_format = "raw" if backing_path.suffix == ".img" else "qcow2"
    subprocess.run(
        ["qemu-img", "create", "-q", "-f", "qcow2", "-F", backing_format, "-b", backing_path, path, "8G"],
        check=True,
    )
    return path


class Machine:
    def __init__(self, disk_path: Path) -> None:
        self.disk_path = disk_path
        self.log_file = disk_path.with_suffix(".log").open("a")
        self.start()

    def start(self) -> None:
        # Same as mise/tasks/start
        self.console = pexpect.spawn(
            "qemu-system-aarch64",
            [
                *("-machine", "virt"),
                *("-cpu", "cortex-a53"),
                *("-smp", "4"),
                *("-m", "512M"),
                *("-bios", str(BUILD_FOLDER_PATH / "bootloaders/u-boot/output/u-boot.bin")),
                *("-device", "sbsa-gwdt"),
                *("-action", "watchdog=reset"),
                *("-drive", f"if=virtio,format=qcow2,file={self.disk_path},discard=unmap,detect-zeroes=unmap"),
                *("-device", "virtio-gpu-pci"),
                *("-nic", "user,model=virtio-net-pci"),
                "-nographic",
            ],
            encoding="utf-8",
            codec_errors="replace",
            logfile=self.log_file,
        )

    def cut_power(self) -> None:
        self.console.close(force=True)

    def power_off(self) -> None:
        # Even if something inhibits it
        self.console.sendline("systemctl start --job-mode=replace-irreversibly --no-block poweroff.target")
        self.console.expect(pexpect.EOF, timeout=200)
        self.console.close()

    def wait_for(self, pattern: str, timeout: float) -> str:
        """Returns the first group of the pattern, or everything if there is none."""
        self.console.expect(pattern, timeout=timeout)
        match = self.console.match
        assert isinstance(match, re.Match)
        return match[1] if match.lastindex else match[0]

    def wait_for_kernel(self, timeout: float = 200) -> str:
        """Returns the slot (a or b) whose kernel is started."""
        return self.wait_for(r"Kernel command line: [^\n]*root=PARTLABEL=system-([ab])", timeout)

    def wait_for_login(self, timeout: float = 400) -> None:
        """root is logged in automatically, so there is nothing to type."""
        self.wait_for(r"root@jean-loup \([AB]\)", timeout)
        # A simple shell, whose output is easy to read
        prompt = f"'{PROMPT[:2]}''{PROMPT[2:]}'"  # Not the same text, because what is typed is also in the output
        self.console.sendline(f"exec env TERM=dumb PS1={prompt} bash --noprofile --norc --noediting")
        self.console.expect_exact(PROMPT, timeout=60)
        self.console.sendline("stty -echo")
        self.console.expect_exact(PROMPT, timeout=60)

    def run(self, command: str, timeout: float = 60, *, check: bool = True) -> str:
        self.console.sendline(f'{command}\necho "<$?>"')
        exit_code = int(self.wait_for(r"<(\d+)>\r*\n", timeout))
        output = str(self.console.before).replace(PROMPT, "").replace("\r", "").strip()
        self.console.expect_exact(PROMPT, timeout=timeout)
        assert not check or exit_code == 0, f"{command} has failed ({exit_code}): {output}"
        return output

    @property
    def slot(self) -> str:
        match = re.search(r"root=PARTLABEL=system-([ab])", self.run("cat /proc/cmdline"))
        assert match
        return match[1]

    def wait_for_end_of_boot(self) -> str:
        return self.run("systemctl is-system-running --wait", timeout=400, check=False)

    def slot_state(self, slot: str) -> dict[str, int]:
        """What EFI Boot Guard knows about the slot."""
        command = "bg_printenv --filepath=/mnt/BGENV.DAT --raw --output=revision,ustate,in_progress"
        output = self.run(self._with_config(slot, command))
        return {name.lower(): int(value) for name, value in re.findall(r"^(\w+)=(\d+)$", output, re.MULTILINE)}

    def change_slot_state(self, slot: str, **values: int) -> None:
        options = " ".join(f"--{name}={value}" for name, value in values.items())
        self.run(self._with_config(slot, f"bg_setenv --filepath=/mnt/BGENV.DAT --preserve {options}"))

    def run_in_slot(self, slot: str, command: str) -> None:
        """The current folder is the root of the slot, which can't be the one which is running."""
        self.run(f"mount /dev/disk/by-partlabel/system-{slot} /mnt && ( cd /mnt && {command} ) && umount /mnt")

    @staticmethod
    def _with_config(slot: str, command: str) -> str:
        return f"mount /dev/disk/by-partlabel/config-{slot} /mnt && {command} && umount /mnt"
