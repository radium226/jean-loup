from conftest import StartMachine
from machine import Machine


def test_boot(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    assert machine.slot == "a"
    assert machine.wait_for_end_of_boot() == "running"

    # Logged in automatically
    assert {line.split()[1] for line in machine.run("who").splitlines()} == {"tty1", "ttyAMA0"}

    # pacman doesn't complain when an option is at the wrong place
    assert "usr/include/*" in machine.run("pacman-conf NoExtract").splitlines()

    # The application is installed, with its dependencies
    assert machine.run("jean-loup --version").endswith("0.1.0")

    # Network
    machine.run("until getent hosts archlinuxarm.org; do sleep 1; done")

    # /data is expanded to the end of the disk
    assert int(machine.run("df --output=size --block-size=1M /data | tail -1")) > 3000

    # Only /data is kept
    machine_id = machine.run("cat /etc/machine-id")
    assert len(machine_id) == 32
    machine.run("echo kept >/data/app/marker; echo lost >/root/marker")
    reboot(machine)
    assert machine.run("cat /etc/machine-id") == machine_id
    assert machine.run("cat /data/app/marker") == "kept"
    machine.run("test ! -e /root/marker")
    assert len(machine.run("journalctl --list-boots --quiet --no-pager").splitlines()) == 2


def test_watchdog(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    machine.console.sendline("echo c >/proc/sysrq-trigger")
    machine.wait_for("Kernel panic", 60)
    machine.wait_for("U-Boot 20", 90)
    machine.wait_for_login()
    assert machine.slot == "a"


def reboot(machine: Machine) -> None:
    machine.console.sendline("systemctl reboot")
    machine.wait_for("U-Boot 20", 200)
    machine.wait_for_login()
