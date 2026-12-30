from radium226.jean_loup.system_builder.bootloaders.efibootguard.slot_config import kernel_arguments
from radium226.jean_loup.system_builder.slots import SLOTS


def test_each_slot_boots_its_own_partition() -> None:
    slot_a, slot_b = SLOTS
    assert "root=PARTLABEL=system-a" in kernel_arguments(slot_a)
    assert "root=PARTLABEL=system-b" in kernel_arguments(slot_b)


def test_the_first_slot_boots_after_the_installation() -> None:
    slot_a, slot_b = SLOTS
    assert slot_a.initial_revision > slot_b.initial_revision
