from pathlib import Path

from click.testing import CliRunner

from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.cli import cli
from radium226.jean_loup.system_builder.locks import shared_lock


def test_clean_removes_the_build_folder(tmp_path: Path) -> None:
    build_folder_path = tmp_path / "build"
    (build_folder_path / "rootfs").mkdir(parents=True)
    result = CliRunner().invoke(cli, ["--build-folder", str(build_folder_path), "clean"])
    assert result.exit_code == 0
    assert not build_folder_path.exists()


def test_clean_fails_during_a_build(tmp_path: Path) -> None:
    with shared_lock(BuildFolder(tmp_path).lock_file_path(Step.ROOTFS)):
        result = CliRunner().invoke(cli, ["--build-folder", str(tmp_path), "clean"])
    assert result.exit_code == 1
    assert "A build is running!" in result.output
    assert tmp_path.exists()
