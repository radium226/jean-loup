from pathlib import Path

from click import command, pass_obj

from radium226.jean_loup.system_builder import image
from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.namespace import enter_namespace

from .write_settings import with_settings_file


@command("build-image")
@with_settings_file
@pass_obj
def build_image(build_folder: BuildFolder, settings_file_path: Path) -> None:
    """Assemble the disk image, with its bootloaders, and the settings if there are some."""
    enter_namespace()
    image.build_image(build_folder, settings_file_path)
