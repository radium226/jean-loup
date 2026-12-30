import hashlib
import tarfile
from io import BytesIO
from pathlib import Path

import pytest

from radium226.jean_loup.system_builder.download_cache import DownloadCache, SourceArchive
from radium226.jean_loup.system_builder.shell import BuildError


@pytest.fixture
def remote_file_path(tmp_path: Path) -> Path:
    """An archive which is not in the cache yet."""
    file_path = tmp_path / "remote.tar.gz"
    content = b"int main;"
    with tarfile.open(file_path, "w:gz") as archive:
        member = tarfile.TarInfo("program-1.0/main.c")
        member.size = len(content)
        archive.addfile(member, BytesIO(content))
    return file_path


@pytest.fixture
def source_archive(remote_file_path: Path) -> SourceArchive:
    sha256 = hashlib.sha256(remote_file_path.read_bytes()).hexdigest()
    return SourceArchive("program", remote_file_path.as_uri(), sha256)


def test_the_source_is_extracted_without_its_first_folder(tmp_path: Path, source_archive: SourceArchive) -> None:
    DownloadCache(tmp_path / "cache").extract_source(source_archive, tmp_path / "source")
    assert (tmp_path / "source/main.c").read_text() == "int main;"


def test_the_source_is_only_downloaded_once(
    tmp_path: Path, source_archive: SourceArchive, remote_file_path: Path
) -> None:
    download_cache = DownloadCache(tmp_path / "cache")
    download_cache.extract_source(source_archive, tmp_path / "source-1")
    remote_file_path.unlink()
    download_cache.extract_source(source_archive, tmp_path / "source-2")
    assert (tmp_path / "source-2/main.c").exists()


def test_a_damaged_archive_is_downloaded_again(tmp_path: Path, source_archive: SourceArchive) -> None:
    download_cache = DownloadCache(tmp_path / "cache")
    download_cache.folder_path.mkdir()
    (download_cache.folder_path / source_archive.file_name).write_text("damaged")
    download_cache.extract_source(source_archive, tmp_path / "source")
    assert (tmp_path / "source/main.c").exists()


def test_a_wrong_checksum_stops_the_build(tmp_path: Path, remote_file_path: Path) -> None:
    download_cache = DownloadCache(tmp_path / "cache")
    source_archive = SourceArchive("program", remote_file_path.as_uri(), sha256="0" * 64)
    with pytest.raises(BuildError, match="checksum"):
        download_cache.extract_source(source_archive, tmp_path / "source")
    assert list(download_cache.folder_path.iterdir()) == []


def test_an_empty_cache_forgets_the_previous_downloads(tmp_path: Path) -> None:
    (tmp_path / "old-download").touch()
    DownloadCache.create_empty(tmp_path)
    assert not (tmp_path / "old-download").exists()
