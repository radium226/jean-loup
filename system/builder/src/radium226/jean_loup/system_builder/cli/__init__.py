"""The command line, with one module for each command."""

from pathlib import Path

from click import Context, group, option, pass_context
from click import Path as PathType

from radium226.jean_loup.system_builder.build_folder import BuildFolder

from .build import build
from .clean import clean
from .start import start


@group()
@option(
    "--build-folder",
    "build_folder_path",
    type=PathType(path_type=Path, file_okay=False, resolve_path=True),
    default="build",
    show_default=True,
    help="Where everything is built.",
)
@pass_context
def cli(context: Context, build_folder_path: Path) -> None:
    """Build the system of Jean-Loup, and start it in QEMU."""
    context.obj = BuildFolder(build_folder_path)


cli.add_command(build)
cli.add_command(clean)
cli.add_command(start)
