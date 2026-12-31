"""Compiles the files of the packages with the cross-compiler of the host, which is not emulated.

In the chroot, the client of distcc only runs the preprocessor and the linker.
"""

import socket
import subprocess
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from shutil import which

from radium226.jean_loup.system_builder.bootloaders.cross_compilation import ARM_PLATFORM
from radium226.jean_loup.system_builder.shell import BuildError, capture, log

HOST = "127.0.0.1"
START_TIMEOUT = 10  # In seconds

# How the compilers are called in the chroot, and their name on the host
COMPILER_NAMES = {
    f"{prefix}{name}": f"{ARM_PLATFORM}-{cross_name}"
    for prefix in ("", "aarch64-unknown-linux-gnu-")
    for name, cross_name in {"cc": "gcc", "gcc": "gcc", "c++": "g++", "g++": "g++"}.items()
}


def can_use_distcc(chroot_folder_path: Path) -> bool:
    """Tell if the host has distcc, and a cross-compiler which is compatible with the compiler of the chroot."""
    for program in ("distccd", f"{ARM_PLATFORM}-g++"):
        if which(program) is None:
            log(f"{program} is not installed: everything will be compiled with the emulation, which is slower")
            return False

    host_version = capture(f"{ARM_PLATFORM}-gcc", "-dumpfullversion").strip()
    chroot_version = next((chroot_folder_path / "usr/lib/gcc/aarch64-unknown-linux-gnu").iterdir()).name
    if _major(host_version) != _major(chroot_version):
        log(
            f"The compilers are too different (host: {host_version}, chroot: {chroot_version}): "
            "everything will be compiled with the emulation, which is slower"
        )
        return False
    return True


def _major(version: str) -> str:
    return version.partition(".")[0]


@contextmanager
def distcc_server(work_folder_path: Path) -> Generator[str]:
    """Start a server which is only for this build, and return its address."""
    compilers_folder_path = work_folder_path / "compilers"
    compilers_folder_path.mkdir()
    for name, cross_name in COMPILER_NAMES.items():
        compiler_file_path = compilers_folder_path / name
        compiler_file_path.write_text(f'#!/bin/sh\nexec /usr/bin/{cross_name} "$@"\n')
        compiler_file_path.chmod(0o755)

    # The only programs that the server accepts to run
    allowed_commands_file_path = work_folder_path / "distcc-commands"
    allowed_commands_file_path.write_text("".join(f"{compilers_folder_path / name}\n" for name in COMPILER_NAMES))

    port = _find_free_port()
    log(f"Starting distcc on the port {port}...")
    process = subprocess.Popen(
        [
            *("distccd", "--daemon", "--no-detach"),
            *("--listen", HOST, "--allow", HOST, "--port", str(port)),
            # The client already shows the files which could not be compiled here
            *("--log-stderr", "--log-level", "critical"),
        ],
        env={
            "PATH": f"{compilers_folder_path}:/usr/bin",
            "DISTCC_CMDLIST": str(allowed_commands_file_path),
        },
    )
    try:
        _wait_for_server(process, port)
        yield f"{HOST}:{port}"
    finally:
        process.terminate()
        process.wait()


def _find_free_port() -> int:
    with socket.create_server((HOST, 0)) as server:
        return server.getsockname()[1]


def _wait_for_server(process: subprocess.Popen, port: int) -> None:
    deadline = time.monotonic() + START_TIMEOUT
    while process.poll() is None and time.monotonic() < deadline:
        try:
            socket.create_connection((HOST, port)).close()
        except ConnectionRefusedError:
            time.sleep(0.1)
        else:
            return
    raise BuildError("distccd doesn't start!")
