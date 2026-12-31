from base64 import b64decode
from io import BytesIO

from PIL import Image

from conftest import StartMachine

VIRTUAL_CAMERA = """
"Virtual":
  supported_formats:
  - width: 640
    height: 480
    frame_rates: [30]
  test_pattern: "bars"
"""


def test_no_camera(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    version = machine.run("pacman -Q rpicam-apps 2>/dev/null").split()[1].partition("-")[0]
    assert f"rpicam-apps build: {version}" in machine.run("rpicam-still --version")
    assert "No cameras available!" in machine.run("rpicam-still --list-cameras")


def test_picture_of_a_virtual_camera(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    machine.run(f"cat >/usr/share/libcamera/pipeline/virtual/virtual.yaml <<'EOF'{VIRTUAL_CAMERA}EOF")
    # Where rpicam-still takes the memory of the pictures on a Raspberry Pi
    machine.run("ln -s system /dev/dma_heap/vidbuf_cached")

    machine.run("rpicam-still --no-raw --immediate --nopreview -o picture.jpg")

    picture = Image.open(BytesIO(b64decode(machine.run("base64 picture.jpg"))))
    assert picture.format == "JPEG"
    assert picture.size == (640, 480)
    # The bars go from white to black
    pixel_count_by_brightness = picture.convert("L").histogram()
    assert any(pixel_count_by_brightness[:40])
    assert any(pixel_count_by_brightness[-40:])
