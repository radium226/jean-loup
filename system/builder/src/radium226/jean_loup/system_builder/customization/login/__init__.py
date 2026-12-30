from pyinfra.api.deploy import deploy

from radium226.jean_loup.system_builder.customization.operations import create_folder, write_file


@deploy("Login")
def customize_login() -> None:
    """Log root in automatically on the consoles."""
    create_folder("/etc/credstore", mode="700")
    # getty@.service and serial-getty@.service give this credential to agetty
    write_file("root", "/etc/credstore/agetty.autologin", mode="600")
