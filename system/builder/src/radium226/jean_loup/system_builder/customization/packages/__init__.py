from pyinfra.api.deploy import deploy
from pyinfra.operations import files

from radium226.jean_loup.system_builder.rootfs.no_extract import NO_EXTRACT_OPTION


@deploy("Packages")
def customize_packages() -> None:
    files.line(
        name="Never install what is useless on the machine, even during the upgrades",
        path="/etc/pacman.conf",
        # Replaced where it is: at the end of the file, it would be an option of the last repository
        line="^#NoExtract.*",
        replace=NO_EXTRACT_OPTION,
    )
