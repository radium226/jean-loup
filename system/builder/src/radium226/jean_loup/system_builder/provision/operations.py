"""The operations of pyinfra which are used by several topics. By default, everything belongs to root."""

from io import StringIO
from pathlib import Path

from pyinfra.operations import files


def create_folder(path: str, mode: str = "755") -> None:
    files.directory(name=f"Create {path}", path=path, user="root", group="root", mode=mode)


def copy_file(source_file_path: Path, path: str, mode: str = "644") -> None:
    files.put(name=f"Write {path}", src=str(source_file_path), dest=path, user="root", group="root", mode=mode)


def write_file(content: str, path: str, mode: str = "644") -> None:
    files.put(name=f"Write {path}", src=StringIO(content), dest=path, user="root", group="root", mode=mode)
