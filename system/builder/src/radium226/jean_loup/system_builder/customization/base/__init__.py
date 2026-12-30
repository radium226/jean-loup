from pathlib import Path

from pyinfra.api.deploy import deploy
from pyinfra.operations import files, server

from radium226.jean_loup.system_builder.customization.operations import write_file
from radium226.jean_loup.system_builder.shell import capture

HOSTNAME = "jean-loup"
LOCALE = "C.UTF-8"
KEYMAP = "us"
TIMEZONE = "Europe/Paris"
# There is no SSH, so this is only for the consoles, where root is logged in automatically anyway
ROOT_PASSWORD = "root"  # noqa: S105

PROMPT_FILE_PATH = Path(__file__).with_name("prompt.bash")


@deploy("Base")
def customize_base() -> None:
    write_file(f"{HOSTNAME}\n", "/etc/hostname")
    write_file(f"LANG={LOCALE}\n", "/etc/locale.conf")
    write_file(f"KEYMAP={KEYMAP}\n", "/etc/vconsole.conf")

    files.link(
        name="Set the timezone",
        path="/etc/localtime",
        target=f"../usr/share/zoneinfo/{TIMEZONE}",
    )

    server.user(
        name="Set the root password",
        user="root",
        password=_hash_password(ROOT_PASSWORD),
        ensure_home=False,
    )

    # Not in /etc/profile.d, which is only read by login shells
    files.block(
        name="Show the slot of the running system (A or B) in the prompt",
        path="/etc/bash.bashrc",
        marker="# {mark} jean-loup",
        content=PROMPT_FILE_PATH.read_text().rstrip("\n"),
    )


def _hash_password(password: str) -> str:
    return capture("openssl", "passwd", "-6", "-stdin", stdin=password).strip()
