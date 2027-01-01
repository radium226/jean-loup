from click import INT, UNPROCESSED, argument, command, option, pass_obj

from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.machine_types import MachineType
from radium226.jean_loup.system_builder.qemu import DEFAULT_DISK_SIZE, create_disk, qemu_command
from radium226.jean_loup.system_builder.shell import BuildError, replace_process

from .machine_option import with_machine_type


@command(context_settings={"ignore_unknown_options": True})
@with_machine_type
@option(
    "--disk-size",
    envvar="DISK_SIZE",
    default=DEFAULT_DISK_SIZE,
    show_default=True,
    show_envvar=True,
    help="The size of the disk, when it's created.",
)
@option(
    "--website-port",
    type=INT,
    default=8080,
    show_default=True,
    help="Where the website of the application can be opened: http://localhost:<port>.",
)
@argument("qemu_args", nargs=-1, type=UNPROCESSED)
@pass_obj
def start(
    build_folder: BuildFolder,
    machine_type: MachineType,
    disk_size: str,
    website_port: int,
    qemu_args: tuple[str, ...],
) -> None:
    """Boot the system in QEMU, on the serial console (Ctrl-A X to quit).

    The other arguments are given to QEMU. The changes are kept until the next build.
    """
    build_folder = build_folder.of_machine(machine_type)
    if not build_folder.image_file_path.exists():
        raise BuildError("The system is not built!")

    if not build_folder.disk_file_path.exists():
        create_disk(build_folder.disk_file_path, build_folder.image_file_path, disk_size)

    qemu = qemu_command(machine_type, build_folder, build_folder.disk_file_path, website_port)
    replace_process(*qemu, *qemu_args)
