"""Starts the whole application on this computer, without any camera, PiSugar or Wi-Fi card."""

import os
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from fakes.camera import draw_plant
from fakes.pisugar import create_fake_pisugar
from radium226.jean_loup.app.common.files import write_file
from radium226.jean_loup.app.controller.pictures import Intent, Pictures

PORT = 8080
LOCALHOST = "127.0.0.1"
PICTURE_COUNT = 9
FAKE_PROGRAMS_FOLDER_PATH = Path(__file__).with_name("bin")


def main() -> None:
    # Not the other computers of the network, unless it's asked
    hosts = os.environ.get("JEAN_LOUP_WEBSITE_HOSTS", LOCALHOST).split()
    with TemporaryDirectory(prefix="jl-") as folder:
        folder_path = Path(folder)
        create_fake_pisugar(folder_path)
        _create_pictures(folder_path)
        env = {
            **os.environ,
            "PATH": f"{FAKE_PROGRAMS_FOLDER_PATH}:{os.environ['PATH']}",
            "JEAN_LOUP_SOCKETS_FOLDER": folder,
            "JEAN_LOUP_SYSTEMD_FOLDER": folder,  # Never the one of this computer
            "JEAN_LOUP_DATA_FOLDER": folder,
            "JEAN_LOUP_WEBSITE_HOSTS": " ".join(hosts),
            "JEAN_LOUP_WEBSITE_PORT": str(PORT),
        }
        commands = [
            ("python", "-m", "fakes.camera", folder),
            ("python", "-m", "fakes.pisugar", folder),
            ("python", "-m", "fakes.wifi_hotspot", folder),
            ("python", "-m", "fakes.wifi_client", folder),
            ("jean-loup-controller",),
            ("jean-loup-website",),
        ]
        processes = []
        try:
            for command in commands:
                processes.append(subprocess.Popen(command, env=env))
                time.sleep(0.5)  # The controller needs the other ones
            print("The website is ready:", *(f"http://{host}:{PORT}" for host in hosts))  # noqa: T201
            processes[-1].wait()
        except KeyboardInterrupt:
            pass
        finally:
            for process in reversed(processes):
                process.terminate()
                process.wait()


def _create_pictures(folder_path: Path) -> None:
    """Add the pictures of the last days."""
    pictures = Pictures(folder_path)
    drawing_file_path = folder_path / "drawing.jpg"
    today = datetime.now(UTC).replace(hour=11, minute=0, second=0, microsecond=0)
    for index in range(PICTURE_COUNT):
        taken_at = today - timedelta(days=PICTURE_COUNT - index)
        draw_plant(index + 1, taken_at).save(drawing_file_path)
        pictures.add(drawing_file_path.read_bytes(), taken_at, Intent.TIME_LAPSE)
    write_file(folder_path / "settings.json", b'{"timeLapse": {"enabled": true, "intervalInMinutes": 1440}}')


if __name__ == "__main__":
    main()
