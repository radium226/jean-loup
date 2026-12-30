"""Lets the build be root and give files to other users, without being root on the host."""

import os
import sys
from pathlib import Path

from radium226.jean_loup.system_builder.shell import Argument, BuildError, replace_process, run

ARM_EMULATION_FILE_PATH = Path("/proc/sys/fs/binfmt_misc/qemu-aarch64")

INSIDE_NAMESPACE_VARIABLE = "JEAN_LOUP_INSIDE_NAMESPACE"

# The user becomes root, and the other owners are the ones of /etc/subuid and /etc/subgid
AS_ROOT = ("--map-root-user", "--map-auto")

# Whatever happens, the mounts and the programs which are still running disappear with the namespace
WITH_PRIVATE_MOUNTS_AND_PROCESSES = (
    *("--mount", "--propagation", "private"),
    *("--pid", "--fork", "--kill-child", "--mount-proc"),
)


def enter_namespace() -> None:
    """Start the current command again in a namespace, unless it's already there."""
    if INSIDE_NAMESPACE_VARIABLE in os.environ:
        return

    # The namespace also uses it, but this file is not visible from there
    if not ARM_EMULATION_FILE_PATH.exists():
        raise BuildError("The ARM emulation is not enabled (see qemu-user-static-binfmt)!")

    replace_process(
        "unshare",
        *AS_ROOT,
        *WITH_PRIVATE_MOUNTS_AND_PROCESSES,
        *(sys.executable, "-m", "radium226.jean_loup.system_builder", *sys.argv[1:]),
        env={INSIDE_NAMESPACE_VARIABLE: "true"},
    )


def run_as_root(*command: Argument) -> None:
    """Run a command which can change the files of the other users of the namespace."""
    run("unshare", *AS_ROOT, *command)
