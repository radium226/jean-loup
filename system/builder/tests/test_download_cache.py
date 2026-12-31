import hashlib
from pathlib import Path

import pytest

from radium226.jean_loup.system_builder.download_cache import DownloadCache, SourceArchive
from radium226.jean_loup.system_builder.shell import BuildError


@pytest.fixture
def remote_file_path(tmp_path: Path) -> Path:
    """An archive which is not in the cache yet."""
    file_path = tmp_path / "remote.tar.gz"
    file_path.write_text("The source code")
    return file_path


@pytest.fixture
def source_archive(remote_file_path: Path) -> SourceArchive:
    sha256 = hashlib.sha256(remote_file_path.read_bytes()).hexdigest()
    return SourceArchive("program", remote_file_path.as_uri(), sha256)


def test_the_source_is_only_downloaded_once(
    tmp_path: Path, source_archive: SourceArchive, remote_file_path: Path
) -> None:
    download_cache = DownloadCache(tmp_path / "cache")
    download_cache.fetch_source(source_archive)
    remote_file_path.unlink()
    assert source_archive.is_valid(download_cache.fetch_source(source_archive))


def test_a_damaged_archive_is_downloaded_again(tmp_path: Path, source_archive: SourceArchive) -> None:
    download_cache = DownloadCache(tmp_path / "cache")
    download_cache.folder_path.mkdir()
    (download_cache.folder_path / source_archive.file_name).write_text("damaged")
    assert source_archive.is_valid(download_cache.fetch_source(source_archive))


def test_a_wrong_checksum_stops_the_build(tmp_path: Path, remote_file_path: Path) -> None:
    download_cache = DownloadCache(tmp_path / "cache")
    source_archive = SourceArchive("program", remote_file_path.as_uri(), sha256="0" * 64)
    with pytest.raises(BuildError, match="checksum"):
        download_cache.fetch_source(source_archive)
    assert list(download_cache.folder_path.iterdir()) == []


def test_an_empty_cache_forgets_the_previous_downloads(tmp_path: Path) -> None:
    (tmp_path / "old-download").touch()
    DownloadCache.create_empty(tmp_path)
    assert not (tmp_path / "old-download").exists()
