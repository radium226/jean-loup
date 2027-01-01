from radium226.jean_loup.system_builder.image.slot_config import kernel_arguments
from radium226.jean_loup.system_builder.machine_types import QEMU, RASPBERRY_PI
from radium226.jean_loup.system_builder.slots import SLOTS


def test_each_slot_boots_its_own_partition() -> None:
    slot_a, slot_b = SLOTS
    assert "root=PARTLABEL=system-a" in kernel_arguments(QEMU, slot_a)
    assert "root=PARTLABEL=system-b" in kernel_arguments(QEMU, slot_b)


def test_the_watchdog_of_each_machine_cannot_be_stopped() -> None:
    slot_a, _ = SLOTS
    assert "sbsa_gwdt.nowayout=1" in kernel_arguments(QEMU, slot_a)
    assert "bcm2835_wdt.nowayout=1" in kernel_arguments(RASPBERRY_PI, slot_a)


def test_the_first_slot_boots_after_the_installation() -> None:
    slot_a, slot_b = SLOTS
    assert slot_a.initial_revision > slot_b.initial_revision
