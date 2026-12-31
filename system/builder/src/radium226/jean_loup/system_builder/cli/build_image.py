from click import command, pass_obj

from radium226.jean_loup.system_builder import image
from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.namespace import enter_namespace


@command("build-image")
@pass_obj
def build_image(build_folder: BuildFolder) -> None:
    """Assemble the disk image, with its bootloaders."""
    enter_namespace()
    image.build_image(build_folder)
