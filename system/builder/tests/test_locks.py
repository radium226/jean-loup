from pathlib import Path

from radium226.jean_loup.system_builder.locks import exclusive_lock, is_locked, shared_lock


def test_a_lock_is_released_at_the_end(tmp_path: Path) -> None:
    lock_file_path = tmp_path / "lock"
    with exclusive_lock(lock_file_path):
        assert is_locked(lock_file_path)
    assert not is_locked(lock_file_path)


def test_several_readers_can_share_a_lock(tmp_path: Path) -> None:
    lock_file_path = tmp_path / "lock"
    with shared_lock(lock_file_path), shared_lock(lock_file_path):
        assert is_locked(lock_file_path)
