from click import command, pass_obj

from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.locks import is_locked
from radium226.jean_loup.system_builder.namespace import run_as_root
from radium226.jean_loup.system_builder.shell import BuildError


@command()
@pass_obj
def clean(build_folder: BuildFolder) -> None:
    """Remove what has been built, but not the cache of downloads."""
    if not build_folder.path.exists():
        return

    if any(is_locked(lock_file_path) for lock_file_path in build_folder.locks_folder_path.glob("*")):
        raise BuildError("A build is running!")

    # The files of the systems belong to several users
    run_as_root("rm", "-rf", "--one-file-system", build_folder.path)
