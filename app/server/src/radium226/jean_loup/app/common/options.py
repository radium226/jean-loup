"""The types of the options of the programs. systemd gives most of them with variables."""

from pathlib import Path

from click import Path as PathType

FILE = PathType(dir_okay=False, path_type=Path)
FOLDER = PathType(file_okay=False, path_type=Path)
