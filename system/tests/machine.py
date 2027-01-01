"""A machine in QEMU, which is controlled with its serial console."""

import os
import re
from base64 import b64encode
from datetime import datetime
from pathlib import Path

import pexpect

from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.machine_types import MACHINE_TYPES
from radium226.jean_loup.system_builder.qemu import create_disk, qemu_command

# Set by the test task
MACHINE_TYPE = MACHINE_TYPES[os.environ.get("MACHINE", "qemu")]
BUILD_FOLDER = BuildFolder(Path(__file__).parents[1] / "build").of_machine(MACHINE_TYPE)

PROMPT = "@@@ "


class Machine:
    def __init__(
        self,
        disk_path: Path,
        backing_path: Path | None = None,
        build_folder: BuildFolder = BUILD_FOLDER,
    ) -> None:
        """Its disk only contains what is different from the other one, which is never changed: the image by default."""
        create_disk(disk_path, backing_path or build_folder.image_file_path)
        self.build_folder = build_folder
        self.disk_path = disk_path
        self.log_file = disk_path.with_suffix(".log").open("a")
        self.start()

    def start(self, now: datetime | None = None) -> None:
        """Its clock can have another time than the one of this computer."""
        program, *args = qemu_command(MACHINE_TYPE, self.build_folder, self.disk_path)
        if now is not None:
            args += ["-rtc", f"base={now:%Y-%m-%dT%H:%M:%S}"]
        self.console = pexpect.spawn(
            program,
            args,
            encoding="utf-8",
            codec_errors="replace",
            logfile=self.log_file,
        )

    def cut_power(self) -> None:
        self.console.close(force=True)

    def power_off(self) -> None:
        # Even if something inhibits it
        self.console.sendline("systemctl start --job-mode=replace-irreversibly --no-block poweroff.target")
        self.wait_for_power_off()

    def wait_for_power_off(self, timeout: float = 200) -> None:
        self.console.expect(pexpect.EOF, timeout=timeout)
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
        output = self.run(self._with_boot_partition(slot, command))
        return {name.lower(): int(value) for name, value in re.findall(r"^(\w+)=(\d+)$", output, re.MULTILINE)}

    def change_slot_state(self, slot: str, **values: int) -> None:
        options = " ".join(f"--{name}={value}" for name, value in values.items())
        self.run(self._with_boot_partition(slot, f"bg_setenv --filepath=/mnt/BGENV.DAT --preserve {options}"))

    def run_in_slot(self, slot: str, command: str) -> None:
        """The current folder is the root of the slot, which can't be the one which is running."""
        self.run(f"mount /dev/disk/by-partlabel/system-{slot} /mnt && ( cd /mnt && {command} ) && umount /mnt")

    def copy_to_slot(self, slot: str, folder_path: Path) -> None:
        """Copy the files of the folder, which has the same layout as the root of the slot."""
        for file_path in sorted(path for path in folder_path.rglob("*") if path.is_file()):
            name = file_path.relative_to(folder_path)
            content = b64encode(file_path.read_bytes()).decode()
            self.run_in_slot(slot, f"mkdir -p {name.parent} && base64 -d <<<{content} >{name}")

    @staticmethod
    def _with_boot_partition(slot: str, command: str) -> str:
        return f"mount /dev/disk/by-partlabel/boot-{slot} /mnt && {command} && umount /mnt"
