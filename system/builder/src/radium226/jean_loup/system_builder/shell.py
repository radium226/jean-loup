"""Runs the external programs. The commands are logged, and the build stops as soon as one of them fails."""

import os
import shlex
import subprocess
from collections.abc import Mapping, Sequence
from os import PathLike
from pathlib import Path
from shutil import which
from typing import NoReturn

from click import ClickException, echo

type Argument = str | PathLike[str]


class BuildError(ClickException):
    """Stops the build. The command line only shows its message, without any traceback."""


def log(message: str) -> None:
    echo(f"==> {message}", err=True)


def run(*command: Argument, cwd: Path | None = None, env: Mapping[str, str] | None = None) -> None:
    """Run a command, with some more environment variables."""
    _prepare(command)
    process = subprocess.run(command, cwd=cwd, env=_complete_environment(env), check=False)
    _check_exit_code(command, process.returncode)


def capture(*command: Argument, stdin: str | None = None) -> str:
    """Run a command and return its output."""
    _prepare(command)
    process = subprocess.run(command, input=stdin, stdout=subprocess.PIPE, text=True, check=False)
    _check_exit_code(command, process.returncode)
    return process.stdout


def replace_process(*command: Argument, env: Mapping[str, str] | None = None) -> NoReturn:
    """Become another program, which then has the terminal and the signals for itself."""
    _prepare(command)
    os.execvpe(command[0], command, _complete_environment(env))  # noqa: S606


def _prepare(command: Sequence[Argument]) -> None:
    program = os.fspath(command[0])
    is_path = "/" in program  # Of a program which has just been compiled, for example
    if not is_path and which(program) is None:
        raise BuildError(f"{program} is not installed!")
    echo(f"$ {_format(command)}", err=True)


def _complete_environment(env: Mapping[str, str] | None) -> dict[str, str]:
    return {**os.environ, **(env or {})}


def _check_exit_code(command: Sequence[Argument], exit_code: int) -> None:
    if exit_code != 0:
        raise BuildError(f"This command has failed (exit code: {exit_code}): {_format(command)}")


def _format(command: Sequence[Argument]) -> str:
    return shlex.join(os.fspath(argument) for argument in command)
