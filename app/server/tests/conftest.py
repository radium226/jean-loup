import os
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from radium226.jean_loup.app.common.varlink import connect

StartService = Callable[..., subprocess.Popen[bytes]]

# The ones which replace the hardware
FAKE_SERVICES = {
    "Camera": ("python", "-m", "fakes.camera"),
    "PiSugar": ("python", "-m", "fakes.pisugar"),
    "WifiHotspot": ("python", "-m", "fakes.wifi_hotspot"),
    "WifiClient": ("python", "-m", "fakes.wifi_client"),
}


@pytest.fixture
def sockets_folder(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # Not in tmp_path: the path of a socket has less than 108 characters
    with TemporaryDirectory(prefix="jl-") as folder_path:
        monkeypatch.setenv("JEAN_LOUP_SOCKETS_FOLDER", folder_path)
        monkeypatch.setenv("JEAN_LOUP_SYSTEMD_FOLDER", folder_path)
        yield


@pytest.fixture
def start_service(sockets_folder: None) -> Iterator[StartService]:  # noqa: ARG001
    """Start a service in another process, like systemd does."""
    processes: list[subprocess.Popen[bytes]] = []

    def start(service_name: str, *command: str | Path, **env: str | Path) -> subprocess.Popen[bytes]:
        process = subprocess.Popen(
            command,
            env={**os.environ, **{name: str(value) for name, value in env.items()}},
            cwd=Path(__file__).parent,
        )
        processes.append(process)
        wait_until(lambda: answers(service_name) or process.poll() is not None)
        assert process.poll() is None, f"{service_name} has stopped"
        return process

    yield start
    for process in processes:
        process.terminate()
        process.wait(timeout=10)


def answers(service_name: str) -> bool:
    try:
        with connect(service_name, timeout=10):
            return True
    except FileNotFoundError, ConnectionRefusedError:
        return False  # The socket is created just before the service listens to it


def wait_until(condition: Callable[[], object], timeout: float = 10) -> None:
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "This never happens"
        time.sleep(0.05)
