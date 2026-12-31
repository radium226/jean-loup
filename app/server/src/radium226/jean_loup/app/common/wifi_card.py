"""What the Wi-Fi hotspot and the Wi-Fi client have in common: they share a card, and their networks have a password."""

import re
import subprocess
from collections.abc import Generator
from pathlib import Path

CARDS_FOLDER_PATH = Path("/sys/class/ieee80211")

# Between 8 and 63 printable characters of ASCII, like WPA2 needs
PASSWORD_PATTERN = re.compile(r"[ -~]{8,63}")
LONGEST_NAME = 32  # In bytes


class NoWifiCardError(Exception):
    pass


class InvalidNameError(Exception):
    pass


class InvalidPasswordError(Exception):
    pass


class CommandFailedError(Exception):
    pass


def check_network(name: str, password: str) -> None:
    if not 1 <= len(name.encode()) <= LONGEST_NAME:
        raise InvalidNameError
    if not PASSWORD_PATTERN.fullmatch(password):
        raise InvalidPasswordError


def find_card() -> str:
    card_names = sorted(path.name for path in CARDS_FOLDER_PATH.glob("*"))
    if not card_names:
        raise NoWifiCardError
    return card_names[0]


def run_command(*command: str) -> str:
    process = subprocess.run(command, capture_output=True, text=True, check=False)
    if process.returncode != 0:
        raise CommandFailedError(process.stderr.strip() or f"{command[0]} has failed")
    return process.stdout


def write_config(file_path: Path, config: str) -> None:
    """Write the configuration of a program, which only its user can read because it contains a password."""
    file_path.touch(mode=0o600)
    file_path.write_text(config)


def read_lines(process: subprocess.Popen[str]) -> Generator[str]:
    """Give what a program says until it stops, and copy it to the logs. The program would wait if nobody read it."""
    if process.stdout is not None:
        for line in process.stdout:
            print(line, end="", flush=True)  # noqa: T201
            yield line.strip()


def stop_process(process: subprocess.Popen[str]) -> None:
    process.terminate()
    process.wait()
