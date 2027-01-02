"""Lets the keys of the settings log in remotely as root. Nobody can with a password: the one of root is public."""

from pathlib import Path

from pyinfra.api.deploy import deploy
from pyinfra.operations import files, server

from radium226.jean_loup.system_builder.provision.operations import copy_file, create_folder

FOLDER_PATH = Path(__file__).parent


@deploy("SSH")
def provision_ssh() -> None:
    copy_file(FOLDER_PATH / "sshd.conf", "/etc/ssh/sshd_config.d/10-jean-loup.conf", mode="600")
    create_folder("/usr/local/lib/jean-loup")
    # sshd refuses to run it if somebody else than root can change it
    copy_file(FOLDER_PATH / "list-ssh-keys", "/usr/local/lib/jean-loup/list-ssh-keys", mode="755")
    copy_file(FOLDER_PATH / "notify-ssh-session", "/usr/local/lib/jean-loup/notify-ssh-session", mode="755")
    files.line(
        name="Tell the application who uses SSH",
        path="/etc/pam.d/sshd",
        line="session   optional  pam_exec.so quiet /usr/local/lib/jean-loup/notify-ssh-session",
    )
    create_folder("/etc/systemd/system/sshd.service.d")
    copy_file(FOLDER_PATH / "host-key.conf", "/etc/systemd/system/sshd.service.d/host-key.conf")
    server.shell(
        name="Enable SSH",
        commands=[
            # It would generate other keys at each boot, because /etc is only changed in memory
            "systemctl mask sshdgenkeys.service",
            "systemctl enable sshd.service",
        ],
    )
