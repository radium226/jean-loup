"""What the programs of the root filesystem expect from the kernel: /proc, /sys, /dev, /run and /tmp."""

from collections.abc import Generator
from contextlib import ExitStack, contextmanager
from pathlib import Path

from radium226.jean_loup.system_builder.mounts import bind_mounted, mounted

DEVICE_NAMES = ("full", "null", "random", "tty", "urandom", "zero")

DEVICE_LINKS = {
    "fd": "/proc/self/fd",
    "stdin": "/proc/self/fd/0",
    "stdout": "/proc/self/fd/1",
    "stderr": "/proc/self/fd/2",
}


@contextmanager
def api_filesystems(rootfs_folder_path: Path) -> Generator[None]:
    """Mount them like arch-chroot does, except /sys and /dev: a user namespace can only use the ones of the host."""
    with (
        mounted("proc", rootfs_folder_path / "proc", "nosuid,noexec,nodev"),
        bind_mounted(Path("/sys"), rootfs_folder_path / "sys"),
        mounted("tmpfs", rootfs_folder_path / "dev", "mode=0755,nosuid"),
        _devices(rootfs_folder_path / "dev"),
        mounted("tmpfs", rootfs_folder_path / "run", "mode=0755,nosuid,nodev"),
        mounted("tmpfs", rootfs_folder_path / "tmp", "mode=1777,strictatime,nosuid,nodev"),
    ):
        yield


@contextmanager
def _devices(dev_folder_path: Path) -> Generator[None]:
    for name, target in DEVICE_LINKS.items():
        (dev_folder_path / name).symlink_to(target)

    with ExitStack() as mounts:
        for name in DEVICE_NAMES:
            (dev_folder_path / name).touch()
            mounts.enter_context(bind_mounted(Path("/dev") / name, dev_folder_path / name))

        shared_memory_folder_path = dev_folder_path / "shm"
        shared_memory_folder_path.mkdir()
        mounts.enter_context(mounted("tmpfs", shared_memory_folder_path, "mode=1777,nosuid,nodev"))
        yield


@contextmanager
def host_dns(rootfs_folder_path: Path) -> Generator[None]:
    """Let the programs of the root filesystem resolve names, with the configuration of the host."""
    with bind_mounted(Path("/etc/resolv.conf"), rootfs_folder_path / "etc/resolv.conf"):
        yield
