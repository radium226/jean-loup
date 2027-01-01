"""What only the real Raspberry Pi uses. QEMU doesn't simulate its Wi-Fi chip and firmware, so this checks the files."""

import pytest

from conftest import StartMachine
from machine import MACHINE_TYPE
from radium226.jean_loup.system_builder.machine_types import RASPBERRY_PI

pytestmark = pytest.mark.skipif(MACHINE_TYPE is not RASPBERRY_PI, reason="Only for the Raspberry Pi")

# What the kernel looks for on a Zero 2 W: its Wi-Fi chip is a BCM43430/1
WIFI_FIRMWARE_PATH = "/usr/lib/firmware/updates/brcm/brcmfmac43430-sdio.raspberrypi,model-zero-2-w"


def test_what_the_raspberry_pi_needs_is_there(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"

    for extension in ("bin", "txt"):
        machine.run(f"test -s {WIFI_FIRMWARE_PATH}.{extension}")

    # The first boot has expanded the last partition, but the chip still finds the first one: FAT32, then GPT
    partition_types = machine.run("head -c 512 /dev/mmcblk0 | od -v -A n -t x1 -j 450 -N 17 -w1 | sed -n '1p;17p'")
    assert partition_types.split() == ["0c", "ee"]


def test_the_camera_can_be_plugged_later(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"

    # QEMU has no camera, so its sensor is expected but doesn't answer
    machine.run("grep -qx imx219 /sys/bus/i2c/devices/*/name")
    failure_count = "journalctl --dmesg --quiet --no-pager --grep 'imx219 failed' | wc -l"
    first_count = int(machine.run(failure_count))
    # In a file, because Linux writes on the console at the same time
    machine.run("curl --silent --output /root/camera.json http://localhost/api/camera")
    assert machine.run("cat /root/camera.json") == '{"isConnected":false}'
    # Its service, which isn't root, has made the driver try again
    assert int(machine.run(failure_count)) > first_count
