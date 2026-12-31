"""Takes a picture with rpicam-still."""

import subprocess
from pathlib import Path

TIMEOUT = 60  # In seconds


class NoCameraError(Exception):
    pass


class CameraFailedError(Exception):
    pass


def take_picture(file_path: Path) -> None:
    command = [
        "rpicam-still",
        "--nopreview",
        "--immediate",
        "--no-raw",
        *("--encoding", "jpg"),
        *("--output", file_path),
    ]
    try:
        process = subprocess.run(command, stderr=subprocess.PIPE, text=True, timeout=TIMEOUT, check=False)
    except subprocess.TimeoutExpired as error:
        raise CameraFailedError(f"rpicam-still is still running after {TIMEOUT} seconds") from error
    except OSError as error:
        raise CameraFailedError(str(error)) from error

    if "no cameras available" in process.stderr.lower():
        raise NoCameraError
    if process.returncode != 0:
        raise CameraFailedError(_last_line(process.stderr) or f"rpicam-still has failed ({process.returncode})")


def _last_line(text: str) -> str:
    return text.strip().rpartition("\n")[2]
