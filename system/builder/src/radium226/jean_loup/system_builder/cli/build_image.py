from pathlib import Path

from click import command, pass_obj

from radium226.jean_loup.system_builder import image
from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.machine_types import MachineType
from radium226.jean_loup.system_builder.namespace import enter_namespace

from .machine_option import with_machine_type
from .write_settings import with_settings_file


@command("build-image")
@with_machine_type
@with_settings_file
@pass_obj
def build_image(build_folder: BuildFolder, machine_type: MachineType, settings_file_path: Path) -> None:
    """Assemble the disk image, with its bootloaders, and the settings if there are some."""
    enter_namespace()
    image.build_image(machine_type, build_folder.of_machine(machine_type), settings_file_path)
