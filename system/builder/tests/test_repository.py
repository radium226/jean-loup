from pathlib import Path

from radium226.jean_loup.system_builder.arch_linux.pacman import CONFIG_FILE_PATH, REPOSITORY_MOUNT_PATH
from radium226.jean_loup.system_builder.arch_linux.repository import REPOSITORY_NAME, Repository


def test_an_empty_repository_has_a_database(tmp_path: Path) -> None:
    repository = Repository(tmp_path)
    repository.create()
    assert repository.database_file_path.exists()


def test_pacman_knows_where_the_repository_is() -> None:
    config = CONFIG_FILE_PATH.read_text()
    assert f"[{REPOSITORY_NAME}]\nSigLevel = Never\nServer = file://{REPOSITORY_MOUNT_PATH}\n" in config
