"""Lets several builds run at the same time, without reading what another one is still writing."""

import fcntl
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def exclusive_lock(file_path: Path) -> Generator[None]:
    """Wait until nobody else has the lock, to write."""
    with _lock(file_path, fcntl.LOCK_EX):
        yield


@contextmanager
def shared_lock(file_path: Path) -> Generator[None]:
    """Wait until nobody writes. Several processes can read at the same time."""
    with _lock(file_path, fcntl.LOCK_SH):
        yield


def is_locked(file_path: Path) -> bool:
    try:
        with _lock(file_path, fcntl.LOCK_EX | fcntl.LOCK_NB):
            return False
    except BlockingIOError:
        return True


@contextmanager
def _lock(file_path: Path, operation: int) -> Generator[None]:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    # Only opened to be read, because the file can belong to another user
    if not file_path.exists():
        file_path.touch()
    # Python doesn't give the file to the programs it runs, so none of them can keep the lock
    with file_path.open() as file:
        fcntl.flock(file, operation)
        yield
