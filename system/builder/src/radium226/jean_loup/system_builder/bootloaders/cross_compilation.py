import os
from collections.abc import Mapping
from pathlib import Path

from radium226.jean_loup.system_builder.shell import run

# The name of the platform for autoconf, and the prefix of the compiler
ARM_PLATFORM = "aarch64-linux-gnu"
CROSS_COMPILE = f"{ARM_PLATFORM}-"


def make(*arguments: str, folder_path: Path, env: Mapping[str, str] | None = None) -> None:
    """Run make with all the cores."""
    run("make", f"-j{os.process_cpu_count()}", *arguments, cwd=folder_path, env=env)
