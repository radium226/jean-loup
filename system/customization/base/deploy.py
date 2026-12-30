import subprocess
from io import StringIO
from pathlib import Path

from pyinfra.operations import files, server

HOSTNAME = "jean-loup"
LOCALE = "C.UTF-8"
KEYMAP = "us"
TIMEZONE = "Europe/Paris"
# There is no SSH, so this is only for the consoles, where root is logged in automatically anyway
ROOT_PASSWORD = "root"

for path, content in {
    "/etc/hostname": HOSTNAME,
    "/etc/locale.conf": f"LANG={LOCALE}",
    "/etc/vconsole.conf": f"KEYMAP={KEYMAP}",
}.items():
    files.put(
        name=f"Write {path}",
        src=StringIO(f"{content}\n"),
        dest=path,
        user="root",
        group="root",
        mode="644",
    )

files.link(
    name="Set the timezone",
    path="/etc/localtime",
    target=f"../usr/share/zoneinfo/{TIMEZONE}",
)

server.user(
    name="Set the root password",
    user="root",
    # Hashed on the host
    password=subprocess.run(
        ["openssl", "passwd", "-6", "-stdin"],
        input=ROOT_PASSWORD,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip(),
    ensure_home=False,
)

# Not in /etc/profile.d, which is only read by login shells
files.block(
    name="Show the slot of the running system (A or B) in the prompt",
    path="/etc/bash.bashrc",
    marker="# {mark} jean-loup",
    content=Path(__file__).with_name("prompt.bash").read_text().rstrip("\n"),
)
