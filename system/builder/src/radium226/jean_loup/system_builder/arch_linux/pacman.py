"""Installs packages with the pacman of the host, because the one of the ARM system would be emulated.

pacstrap does the same thing, but it can't be used in a user namespace: it mounts its own /dev and /sys.
"""

from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from radium226.jean_loup.system_builder.arch_linux.api_filesystems import api_filesystems
from radium226.jean_loup.system_builder.arch_linux.keyring import create_keyring
from radium226.jean_loup.system_builder.arch_linux.repository import Repository
from radium226.jean_loup.system_builder.download_cache import DownloadCache
from radium226.jean_loup.system_builder.locks import exclusive_lock, shared_lock
from radium226.jean_loup.system_builder.mounts import bind_mounted, mounted
from radium226.jean_loup.system_builder.shell import Argument, log, run

CONFIG_FILE_PATH = Path(__file__).with_name("pacman.conf")

# The initramfs is generated when the system is provisioned, so pacman doesn't have to
DISABLED_HOOK_NAMES = ("90-mkinitcpio-install.hook",)

# The path of the socket of gpg-agent can't be longer than ~100 characters, so the keyring needs a short one.
# And pacman.conf needs to know where the repository and the other options are.
MOUNT_FOLDER_PATH = Path("/mnt")
KEYRING_MOUNT_PATH = MOUNT_FOLDER_PATH / "keyring"
REPOSITORY_MOUNT_PATH = MOUNT_FOLDER_PATH / "repository"
OPTIONS_FILE_PATH = MOUNT_FOLDER_PATH / "options.conf"


@dataclass(frozen=True)
class Pacman:
    """What pacman uses on the host, whatever the root filesystem is."""

    work_folder_path: Path
    download_cache: DownloadCache
    repository: Repository
    # More lines for the [options] of pacman.conf
    options: str = ""

    def install(self, rootfs_folder_path: Path, package_names: Sequence[str]) -> None:
        """Install the latest versions. What is already installed is also upgraded, so that everything is compatible."""
        with self._keyring_and_repository():
            pacman = self._command(rootfs_folder_path)
            self._download(pacman, package_names)

            # If something is still missing, it's downloaded in the first folder, which is not shared
            missing_packages_folder_path = self.work_folder_path / "missing-packages"
            missing_packages_folder_path.mkdir(exist_ok=True)
            with api_filesystems(rootfs_folder_path):
                run(
                    *pacman,
                    *("--cachedir", missing_packages_folder_path),
                    *("--cachedir", self.download_cache.packages_folder_path),
                    *("--cachedir", REPOSITORY_MOUNT_PATH),
                    *("--sync", "--refresh", "--sysupgrade", "--needed"),
                    *package_names,
                )

    def install_our_package(self, rootfs_folder_path: Path, package_name: str) -> None:
        """Install a package of the repository, without changing what is already installed."""
        with self._keyring_and_repository(), api_filesystems(rootfs_folder_path):
            package_file_name = self.repository.find(package_name).name
            run(*self._command(rootfs_folder_path), "--upgrade", REPOSITORY_MOUNT_PATH / package_file_name)

    def _command(self, rootfs_folder_path: Path) -> tuple[Argument, ...]:
        return (
            "pacman",
            *("--config", CONFIG_FILE_PATH),
            *("--root", rootfs_folder_path),
            *("--dbpath", rootfs_folder_path / "var/lib/pacman"),
            *("--gpgdir", KEYRING_MOUNT_PATH),
            *("--hookdir", self._disable_hooks()),
            "--disable-sandbox",
            "--noconfirm",
        )

    def _download(self, pacman: Sequence[Argument], package_names: Sequence[str]) -> None:
        packages_folder_path = self.download_cache.packages_folder_path
        log(f"Downloading the packages which are not in {packages_folder_path}...")
        packages_folder_path.mkdir(parents=True, exist_ok=True)
        # The other worktrees use the same cache, but only the download has to wait for them
        with exclusive_lock(self.download_cache.packages_lock_file_path):
            run(
                *pacman,
                *("--cachedir", packages_folder_path),
                # So that our own packages are never copied to the shared cache
                *("--cachedir", REPOSITORY_MOUNT_PATH),
                *("--sync", "--refresh", "--sysupgrade", "--downloadonly"),
                *package_names,
            )

    def _disable_hooks(self) -> Path:
        folder_path = self.work_folder_path / "hooks"
        folder_path.mkdir(parents=True, exist_ok=True)
        for name in DISABLED_HOOK_NAMES:
            hook_file_path = folder_path / name
            # The first build creates it, then several ones can use it at the same time
            if not hook_file_path.is_symlink():
                hook_file_path.symlink_to("/dev/null")
        return folder_path

    @contextmanager
    def _keyring_and_repository(self) -> Generator[None]:
        keyring_folder_path = self.work_folder_path / "keyring"
        keyring_folder_path.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (
            shared_lock(self.repository.lock_file_path),
            mounted("tmpfs", MOUNT_FOLDER_PATH, "mode=0755"),
        ):
            KEYRING_MOUNT_PATH.mkdir()
            REPOSITORY_MOUNT_PATH.mkdir()
            OPTIONS_FILE_PATH.write_text(f"{self.options}\n")
            with (
                bind_mounted(keyring_folder_path, KEYRING_MOUNT_PATH),
                bind_mounted(self.repository.folder_path, REPOSITORY_MOUNT_PATH),
            ):
                create_keyring(KEYRING_MOUNT_PATH)
                yield


def create_root_folders(rootfs_folder_path: Path) -> None:
    """Create what is needed before the first package, with the same permissions as pacstrap: pacman keeps them."""
    for name in ("etc/pacman.d", "var/cache/pacman/pkg", "var/lib/pacman", "var/log"):
        (rootfs_folder_path / name).mkdir(parents=True)
    for name in ("dev", "proc", "run", "sys"):
        (rootfs_folder_path / name).mkdir(mode=0o555)
    tmp_folder_path = rootfs_folder_path / "tmp"
    tmp_folder_path.mkdir()
    tmp_folder_path.chmod(0o1777)
