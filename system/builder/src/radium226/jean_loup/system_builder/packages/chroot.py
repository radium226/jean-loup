"""The ARM system where the packages are built."""

from pathlib import Path

from radium226.jean_loup.system_builder.arch_linux import Pacman, create_root_folders
from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.locks import exclusive_lock
from radium226.jean_loup.system_builder.shell import Argument, capture, log, run

# distcc is only the client: the server is on the host
PACKAGE_NAMES = ("base-devel", "distcc")

# makepkg refuses to run as root
USER_NAME = "builder"
USER_ID = 1000
HOME_FOLDER_PATH = Path("/home") / USER_NAME


def build_package_chroot(build_folder: BuildFolder, pacman: Pacman) -> None:
    with exclusive_lock(build_folder.lock_file_path(Step.PACKAGE_CHROOT)):
        log("Building the system where the packages are built...")
        chroot_folder_path = build_folder.package_chroot_folder_path
        build_folder.package_chroot_ready_file_path.unlink(missing_ok=True)
        run("rm", "-rf", "--one-file-system", chroot_folder_path)
        chroot_folder_path.mkdir(parents=True)

        create_root_folders(chroot_folder_path)
        pacman.repository.create()
        pacman.install(chroot_folder_path, PACKAGE_NAMES)
        run("chroot", chroot_folder_path, "useradd", "--create-home", "--uid", str(USER_ID), USER_NAME)

        build_folder.mark_as_ready(build_folder.package_chroot_ready_file_path)


def run_as_builder(chroot_folder_path: Path, folder_path: Path, *command: Argument, **env: str) -> None:
    run(*_chroot_command(chroot_folder_path, folder_path, command, env))


def capture_as_builder(chroot_folder_path: Path, folder_path: Path, *command: Argument) -> str:
    return capture(*_chroot_command(chroot_folder_path, folder_path, command, env={}))


def _chroot_command(
    chroot_folder_path: Path, folder_path: Path, command: tuple[Argument, ...], env: dict[str, str]
) -> list[Argument]:
    """Run a command in a folder of the chroot, without any environment variable of the host."""
    complete_env = {
        "HOME": str(HOME_FOLDER_PATH),
        "LANG": "C.UTF-8",
        "PATH": "/usr/local/bin:/usr/bin",
        **env,
    }
    return [
        *("chroot", f"--userspec={USER_ID}:{USER_ID}", chroot_folder_path),
        *("env", "--ignore-environment", f"--chdir={folder_path}"),
        *(f"{name}={value}" for name, value in complete_env.items()),
        *command,
    ]
