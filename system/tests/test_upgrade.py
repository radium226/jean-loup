import time
from collections.abc import Callable
from pathlib import Path

import pexpect
import pytest

from conftest import OUTDATED_PACKAGE_NAMES, StartMachine, allow_reboot, inhibit_reboot, outdate_packages
from machine import MACHINE_TYPE, Machine

# The states of EFI Boot Guard
CONFIRMED = 0
INSTALLED = 1
FAILED = 3


def test_upgrade_both_slots(start_machine: StartMachine, outdated_image: Path) -> None:
    machine = start_machine(outdated_image)
    machine.wait_for_login()
    assert machine.slot == "b"
    machine.run("echo lost >/root/marker")

    # The reboot waits for the inhibitor
    inhibit_reboot(machine)
    machine.console.sendline("upgrade-system")
    machine.wait_for("==> Rebooting", 1800)
    with pytest.raises(pexpect.TIMEOUT):
        machine.wait_for("U-Boot 20", 30)
    machine.console.sendintr()
    machine.run("true")
    # Only what is different is copied
    partition_sector_count = int(machine.run("blockdev --getsz /dev/disk/by-partlabel/system-a"))
    assert written_sector_count(machine, "system-a") < partition_sector_count
    # So that there is something to upgrade in the other direction
    outdate_packages(machine, "a", ["bash"])
    allow_reboot(machine)
    machine.console.sendline("systemctl reboot")

    assert machine.wait_for_kernel() == "a"
    machine.wait_for_login()
    wait_for_confirmation(machine, "a")
    assert machine.wait_for_end_of_boot() == "running"
    machine.run("until jean-loup list-events | grep -q 'system upgraded$'; do sleep 1; done", 90)
    assert_versions(machine, [name for name in OUTDATED_PACKAGE_NAMES if name != "bash"])
    assert_only_useful_files(machine)
    assert machine.run("e2label /dev/disk/by-partlabel/system-a") == "system-a"
    assert machine.run("ls -A /boot") == ""
    assert machine.run("cat /data/app/marker") == "kept"
    machine.run("test ! -e /root/marker")

    # Without any inhibitor, it reboots right away
    machine.console.sendline("upgrade-system")
    machine.wait_for("==> Rebooting", 1800)
    assert machine.wait_for_kernel() == "b"
    machine.wait_for_login()
    wait_for_confirmation(machine, "b")
    assert_versions(machine, OUTDATED_PACKAGE_NAMES)
    assert_only_useful_files(machine)
    assert machine.run("cat /data/app/marker") == "kept"
    assert "The slot B is ready" in machine.run("journalctl --no-pager -t upgrade-system -b -1")


def test_nothing_to_upgrade(start_machine: StartMachine, upgraded_image: Path) -> None:
    machine = start_machine(upgraded_image)
    machine.wait_for_login()
    machine.change_slot_state("a", in_progress=0)
    # Not confirmed by the boot of the other slot
    assert machine.slot_state("a")["ustate"] == INSTALLED
    machine.console.sendline("systemctl reboot")
    assert machine.wait_for_kernel() == "a"
    machine.wait_for_login()
    wait_for_confirmation(machine, "a")

    partition_names = ["boot-b", "system-b"]
    written_before = [written_sector_count(machine, name) for name in partition_names]
    assert "There is nothing to upgrade" in machine.run("upgrade-system", timeout=300)
    assert [written_sector_count(machine, name) for name in partition_names] == written_before


def test_reboot_when_the_inhibitor_never_ends(start_machine: StartMachine, outdated_image: Path) -> None:
    machine = start_machine(outdated_image)
    machine.wait_for_login()
    inhibit_reboot(machine)
    machine.console.sendline("upgrade-system")
    machine.wait_for("==> Rebooting\\.", 1800)
    started_at = time.monotonic()
    machine.wait_for("==> Rebooting anyway", 400)
    assert 290 < time.monotonic() - started_at < 330
    assert machine.wait_for_kernel() == "a"
    machine.wait_for_login()
    wait_for_confirmation(machine, "a")


def add_service(machine: Machine, command: str) -> None:
    machine.run_in_slot(
        "a",
        f"printf '[Service]\\nType=oneshot\\nTimeoutStartSec=infinity\\nExecStart={command}\\n'"
        " >etc/systemd/system/broken.service"
        " && ln -s ../broken.service etc/systemd/system/multi-user.target.wants/",
    )


def set_clock_during_boot(machine: Machine) -> None:
    # Otherwise, it would set the right time again at once
    machine.run_in_slot("a", "ln -s /dev/null etc/systemd/system/systemd-timesyncd.service")
    add_service(machine, '/usr/bin/sh -c "sleep 10; date --set tomorrow; sleep 10"')


def add_failed_service(machine: Machine) -> None:
    add_service(machine, "/usr/bin/false")


def add_stuck_service(machine: Machine) -> None:
    add_service(machine, "/usr/bin/sleep infinity")


def crash_kernel(machine: Machine) -> None:
    add_service(machine, '/usr/bin/sh -c "echo c >/proc/sysrq-trigger"')


def remove_kernel(machine: Machine) -> None:
    machine.run("mount /dev/disk/by-partlabel/boot-a /mnt && rm /mnt/Image && umount /mnt")


def erase_root(machine: Machine) -> None:
    # The initramfs waits in emergency mode
    machine.run("dd if=/dev/zero of=/dev/disk/by-partlabel/system-a bs=1M count=8 conv=fsync status=none")


def test_upgrade_when_the_clock_is_set_during_the_boot(start_machine: StartMachine, upgraded_image: Path) -> None:
    """Like on the Raspberry Pi, which only knows the time once it has the network."""
    machine = start_machine(upgraded_image)
    machine.wait_for_login()
    set_clock_during_boot(machine)
    machine.change_slot_state("a", in_progress=0)
    machine.console.sendline("systemctl reboot")
    assert machine.wait_for_kernel() == "a"
    machine.wait_for_login()
    wait_for_confirmation(machine, "a")


@pytest.mark.parametrize(
    "break_slot",
    [add_failed_service, add_stuck_service, crash_kernel, remove_kernel, erase_root],
)
def test_broken_upgrade(
    start_machine: StartMachine, upgraded_image: Path, break_slot: Callable[[Machine], None]
) -> None:
    machine = start_machine(upgraded_image)
    machine.wait_for_login()
    break_slot(machine)
    machine.change_slot_state("a", in_progress=0)
    assert machine.slot_state("a") == {"in_progress": 0, "revision": 4, "ustate": INSTALLED}
    # This boot first finds that the slot A is not running, as the image had to prevent it
    machine.run("until jean-loup list-events | grep -q 'upgrade cancelled$'; do sleep 1; done", 180)
    machine.run("echo a 5 $( </proc/sys/kernel/random/boot_id ) >/data/system/last-upgrade")
    machine.console.sendline("systemctl reboot")

    # The new slot is only tried once, then the old one comes back by itself
    if break_slot is not remove_kernel:
        assert machine.wait_for_kernel() == "a"
    assert machine.wait_for_kernel(timeout=600) == "b"
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"
    assert machine.slot_state("a")["ustate"] == FAILED
    assert machine.slot_state("b") == {"in_progress": 0, "revision": 3, "ustate": CONFIRMED}
    machine.run("until [[ $( jean-loup list-events | grep -c 'upgrade cancelled$' ) == 2 ]]; do sleep 1; done", 90)
    assert machine.run("cat /data/app/marker") == "kept"


@pytest.mark.parametrize(
    ("step", "delay"),
    [
        pytest.param("==> Copying the root", 3, id="copy"),
        pytest.param(f"upgrading {MACHINE_TYPE.kernel_package_name}", 3, id="pacman"),
        pytest.param("==> Copying the kernel", 0.2, id="kernel"),
    ],
)
def test_power_cut(start_machine: StartMachine, outdated_image: Path, step: str, delay: float) -> None:
    machine = start_machine(outdated_image)
    machine.wait_for_login()
    machine.console.sendline("upgrade-system")
    machine.wait_for(step, 1800)
    time.sleep(delay)
    machine.cut_power()

    machine.start()
    assert machine.wait_for_kernel() == "b"
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"
    assert machine.run("cat /data/app/marker") == "kept"

    # What was interrupted doesn't prevent the next upgrade, even if the packages were not completely written
    machine.run(
        "for path in $( find /data/system/pacman -path '*/cache/*.pkg.tar.*' -not -name '*.sig' ); do "
        "dd if=/dev/zero of=${path} bs=64K count=1 conv=notrunc status=none; done"
    )
    machine.console.sendline("upgrade-system")
    assert machine.wait_for_kernel(timeout=1800) == "a"
    machine.wait_for_login()
    wait_for_confirmation(machine, "a")


def wait_for_confirmation(machine: Machine, slot: str) -> None:
    is_active = "[[ $( systemctl show -P ActiveState confirm-upgrade ) == active ]]"
    machine.run(f"while {is_active}; do sleep 1; done", timeout=400)
    assert machine.slot_state(slot)["ustate"] == CONFIRMED


def written_sector_count(machine: Machine, partition_name: str) -> int:
    """How many sectors have been written on the partition since the boot."""
    device_name = f"$( basename $( realpath /dev/disk/by-partlabel/{partition_name} ) )"
    return int(machine.run(f"sync; awk '{{ print $7 }}' /sys/class/block/{device_name}/stat"))


def assert_versions(machine: Machine, package_names: list[str]) -> None:
    for line in machine.run(f"pacman -Q {' '.join(package_names)}").splitlines():
        assert not line.endswith(" 0.1-1")


def assert_only_useful_files(machine: Machine) -> None:
    """The upgraded packages contain documentation and translations, but they are not installed."""
    useless_folders = "/usr/include /usr/share/doc /usr/share/info /usr/share/man /usr/share/locale"
    assert machine.run(f"find {useless_folders} -type f 2>/dev/null", check=False) == "/usr/share/locale/locale.alias"
