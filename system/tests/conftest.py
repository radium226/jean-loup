import fcntl
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from machine import BUILD_FOLDER, MACHINE_TYPE, Machine
from radium226.jean_loup.system_builder.build_folder import BuildFolder

StartMachine = Callable[..., Machine]
GetImage = Callable[[str, Callable[[Path], None]], Path]

SIMULATED_DEVICES_FOLDER_PATH = Path(__file__).with_name("simulated_devices")

# The upgrades of the day can't be predicted, so pacman has to think that these packages are old.
# They are then really downloaded and installed again. The kernel also generates the initramfs.
OUTDATED_PACKAGE_NAMES = [MACHINE_TYPE.kernel_package_name, "bash", "tzdata"]


def outdate_packages(machine: Machine, slot: str, package_names: list[str]) -> None:
    for name in package_names:
        machine.run_in_slot(
            slot,
            f"cd var/lib/pacman/local && mv {name}-[0-9]* {name}-0.1-1"
            f" && sed -i '/^%VERSION%$/{{n;s/.*/0.1-1/}}' {name}-0.1-1/desc",
        )


@pytest.fixture(scope="session")
def shared_image(tmp_path_factory: pytest.TempPathFactory, worker_id: str) -> GetImage:
    """Creates an image only once, even when the tests run in several processes."""
    folder_path = tmp_path_factory.getbasetemp()
    if worker_id != "master":
        folder_path = folder_path.parent

    def get(name: str, prepare: Callable[[Path], None]) -> Path:
        path = folder_path / f"{name}.qcow2"
        with (folder_path / f"{name}.lock").open("w") as lock_file:
            fcntl.flock(lock_file, fcntl.LOCK_EX)
            if not path.exists():
                part_path = folder_path / f"{name}.part"
                prepare(part_path)
                part_path.rename(path)
        return path

    return get


@pytest.fixture(scope="session")
def outdated_image(shared_image: GetImage) -> Path:
    """The slot B is the current one, and has old packages."""

    def prepare(path: Path) -> None:
        machine = Machine(path)
        try:
            machine.wait_for_login()
            outdate_packages(machine, "b", OUTDATED_PACKAGE_NAMES)
            machine.run("echo kept >/data/app/marker")
            machine.change_slot_state("b", revision=3)
            machine.power_off()
        finally:
            machine.cut_power()

    return shared_image("outdated", prepare)


@pytest.fixture(scope="session")
def upgraded_image(shared_image: GetImage, outdated_image: Path) -> Path:
    """The slot A has just been upgraded from the slot B, but it can't be booted until in_progress is 0."""

    def prepare(path: Path) -> None:
        machine = Machine(path, outdated_image)
        try:
            machine.wait_for_login()
            inhibit_reboot(machine)
            machine.console.sendline("upgrade-system")
            machine.wait_for("==> Rebooting", 1800)
            machine.console.sendintr()
            machine.run("true")
            assert machine.slot_state("a") == {"in_progress": 0, "revision": 4, "ustate": 1}
            machine.change_slot_state("a", in_progress=1)
            machine.power_off()
        finally:
            machine.cut_power()

    return shared_image("upgraded", prepare)


@pytest.fixture(scope="session")
def simulated_image(shared_image: GetImage) -> Path:
    """The slot B is the current one. It has a virtual camera and a simulated PiSugar."""

    def prepare(path: Path) -> None:
        machine = Machine(path)
        try:
            machine.wait_for_login()
            machine.copy_to_slot("b", SIMULATED_DEVICES_FOLDER_PATH)
            # The tests choose the time
            machine.run_in_slot("b", "ln -s /dev/null etc/systemd/system/systemd-timesyncd.service")
            machine.change_slot_state("b", revision=3)
            machine.power_off()
        finally:
            machine.cut_power()

    return shared_image("simulated", prepare)


@pytest.fixture
def start_machine(tmp_path: Path) -> Iterator[StartMachine]:
    machines: list[Machine] = []

    def start(backing_path: Path | None = None, build_folder: BuildFolder = BUILD_FOLDER) -> Machine:
        machine = Machine(tmp_path / f"disk-{len(machines)}.qcow2", backing_path, build_folder)
        machines.append(machine)
        return machine

    yield start
    for machine in machines:
        machine.cut_power()


def inhibit_reboot(machine: Machine) -> None:
    machine.run("systemd-inhibit --what=shutdown --mode=block --why=test sleep 100000 &>/dev/null & disown")
    machine.run("until systemd-inhibit --list | grep -q test; do sleep 1; done")


def allow_reboot(machine: Machine) -> None:
    machine.run("pkill -x -f 'sleep 100000'")
