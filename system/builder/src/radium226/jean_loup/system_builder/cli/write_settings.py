from pathlib import Path

from click import Path as PathType
from click import command, option, pass_obj

from radium226.jean_loup.system_builder import image
from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.machine_types import MachineType

from .machine_option import with_machine_type

with_settings_file = option(
    "--settings-file",
    "settings_file_path",
    type=PathType(path_type=Path, dir_okay=False, resolve_path=True),
    default="settings.json",
    show_default=True,
    help="The settings of the machine.",
)


@command("write-settings")
@with_machine_type
@with_settings_file
@pass_obj
def write_settings(build_folder: BuildFolder, machine_type: MachineType, settings_file_path: Path) -> None:
    """Write the settings in the image, without building it again."""
    image.write_settings(build_folder.of_machine(machine_type), settings_file_path)
