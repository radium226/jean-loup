from io import StringIO

from pyinfra.operations import files

files.directory(
    name="Create /etc/credstore",
    path="/etc/credstore",
    user="root",
    group="root",
    mode="700",
)

# getty@.service and serial-getty@.service give this credential to agetty
files.put(
    name="Log root in automatically on the consoles",
    src=StringIO("root"),
    dest="/etc/credstore/agetty.autologin",
    user="root",
    group="root",
    mode="600",
)
