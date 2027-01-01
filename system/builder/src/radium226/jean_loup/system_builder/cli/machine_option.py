from click import Choice, Context, Parameter, option

from radium226.jean_loup.system_builder.machine_types import MACHINE_TYPES, QEMU, MachineType


def _find_machine_type(_context: Context, _parameter: Parameter, name: str) -> MachineType:
    return MACHINE_TYPES[name]


with_machine_type = option(
    "--machine",
    "machine_type",
    type=Choice(list(MACHINE_TYPES)),
    default=QEMU.name,
    show_default=True,
    callback=_find_machine_type,
    help="Which machine the system is for.",
)
