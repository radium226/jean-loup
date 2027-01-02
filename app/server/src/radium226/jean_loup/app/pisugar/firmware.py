"""Installs the firmware of the PiSugar with its official program. Nothing here decides when: see the controller."""

import logging
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from threading import Event, Timer

from radium226.jean_loup.app.pisugar.connection import i2c_bus

logger = logging.getLogger(__name__)

# The content of the pisugar-firmware package
FOLDER_PATH = Path(os.environ.get("JEAN_LOUP_FIRMWARE_FOLDER", "/usr/lib/pisugar-firmware"))

# In seconds. The program waits forever for the PiSugar to restart, but nothing is written in the meantime. Once it has
# restarted, the program must never be stopped: the PiSugar would be left without any firmware. So it's only stopped
# when its last message is that it's still waiting, and never when it says something unknown, or nothing
RESTART_TIMEOUT = 60

# What the program writes
WAITING = re.compile(r"Waiting for PiSugar bootloader")  # Every 5 seconds
DETECTED = re.compile(r"Detected .* after")
PROGRESS = re.compile(r"Accepted (\d+)/(\d+) bytes")
FAILURE = "Upgrade stopped:"


class FirmwareError(Exception):
    pass


def read_available_version() -> str | None:
    try:
        return (FOLDER_PATH / "version").read_text().strip()
    except OSError:
        return None


def install_firmware(show_progress: Callable[[int], None]) -> None:
    """Write the firmware, and give the progress, in percent."""
    command = ["pisugar-programmer", "-b", str(i2c_bus()), "-r", str(FOLDER_PATH / "pisugar-3-ota.zip")]
    lines: list[str] = []
    is_waiting, is_too_late = Event(), Event()
    try:
        # In its own session, so that Ctrl-C in a terminal doesn't stop it
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=True,
            env=os.environ | {"RUST_LOG": "info"},
        )
    except OSError as error:
        raise FirmwareError(str(error)) from error

    def give_up() -> None:
        if is_waiting.is_set():
            is_too_late.set()
            process.kill()

    timer = Timer(RESTART_TIMEOUT, give_up)
    timer.start()
    with process:
        for line in process.stdout or ():
            logger.info("pisugar-programmer: %s", line.rstrip())
            lines.append(line.strip())
            if WAITING.search(line):
                is_waiting.set()
            elif is_waiting.is_set() or DETECTED.search(line) or PROGRESS.search(line):
                # For good: later, it may also wait again in the middle of its work
                timer.cancel()
                is_waiting.clear()
            if match := PROGRESS.search(line):
                show_progress(100 * int(match[1]) // int(match[2]))
    timer.cancel()
    if is_too_late.is_set():
        raise FirmwareError("The PiSugar has not restarted, so nothing has been written")
    if process.returncode != 0:
        raise FirmwareError(_find_failure(lines) or f"pisugar-programmer has failed ({process.returncode})")


def _find_failure(lines: list[str]) -> str:
    """Return what the program says at the end, or its last line. The other ones are in the logs."""
    failures = [line.removeprefix(FAILURE).strip() for line in lines if line.startswith(FAILURE)]
    return (failures or [line for line in lines if line] or [""])[-1]
