from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest

from conftest import StartMachine

REPOSITORY_FOLDER_PATH = Path(__file__).parents[2] / "packages/build/repository"

# How a machine sees the host, with the network of QEMU
HOST_ADDRESS = "10.0.2.2"

VIRTUAL_CAMERA = """
"Virtual":
  supported_formats:
  - width: 640
    height: 480
    frame_rates: [30]
  test_pattern: "bars"
"""


@pytest.fixture
def repository_url() -> Iterator[str]:
    """Let the machines download our packages which are not in the image."""
    handler = partial(SimpleHTTPRequestHandler, directory=REPOSITORY_FOLDER_PATH)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        Thread(target=server.serve_forever).start()
        yield f"http://{HOST_ADDRESS}:{server.server_port}"
        server.shutdown()


def test_rpicam_still_without_camera(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    version = machine.run("pacman -Q rpicam-apps 2>/dev/null").split()[1].partition("-")[0]
    assert f"rpicam-apps build: {version}" in machine.run("rpicam-still --version")
    assert "No cameras available!" in machine.run("rpicam-still --list-cameras")


def test_picture_of_a_virtual_camera(start_machine: StartMachine, repository_url: str) -> None:
    """Only checks libcamera: rpicam-still needs the raw images of a sensor, which this camera doesn't have."""
    machine = start_machine()
    machine.wait_for_login()
    (tools_file_path,) = REPOSITORY_FOLDER_PATH.glob("libcamera-rpi-tools-*.pkg.tar.xz")
    tools_url = f"{repository_url}/{tools_file_path.name}"
    machine.run(f"curl --fail --silent --retry 10 --retry-connrefused -o tools.pkg.tar.xz '{tools_url}'")
    machine.run("bsdtar -xf tools.pkg.tar.xz -C / usr/bin/cam")
    machine.run(f"cat >/usr/share/libcamera/pipeline/virtual/virtual.yaml <<'EOF'{VIRTUAL_CAMERA}EOF")

    assert "Virtual" in machine.run("cam --list")
    machine.run("cam --camera 1 --capture=1 --stream width=640,height=480 --file=picture-#.bin")
    # NV12: 12 bits for each pixel
    assert int(machine.run("stat --format=%s picture-*.bin")) == 640 * 480 * 3 // 2
    # There is really something on the picture
    assert int(machine.run("od -An -v -tu1 -w1 picture-*.bin | sort -u | wc -l")) > 5
