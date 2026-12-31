from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

from radium226.jean_loup.app.controller.pictures import DiskFullError, Intent, Pictures

NOON = datetime(2026, 6, 15, 12, tzinfo=UTC)


def create_picture() -> bytes:
    output = BytesIO()
    Image.new("RGB", (1600, 1200), "green").save(output, "JPEG")
    return output.getvalue()


def test_pictures_are_found_again_with_their_dates(tmp_path: Path) -> None:
    Pictures(tmp_path).add(create_picture(), NOON, Intent.TIME_LAPSE)
    Pictures(tmp_path).add(create_picture(), NOON.replace(hour=8), Intent.AD_HOC)
    assert [(picture.taken_at, picture.intent) for picture in Pictures(tmp_path).list_all()] == [
        (NOON.replace(hour=8), Intent.AD_HOC),
        (NOON, Intent.TIME_LAPSE),
    ]


def test_a_thumbnail_is_small(tmp_path: Path) -> None:
    picture = Pictures(tmp_path).add(create_picture(), NOON, Intent.AD_HOC)
    assert Image.open(picture.thumbnail_file_path).size == (320, 240)


def test_two_pictures_of_the_same_second_are_both_kept(tmp_path: Path) -> None:
    pictures = Pictures(tmp_path)
    ids = {pictures.add(create_picture(), NOON, Intent.AD_HOC).id for _ in range(2)}
    assert len(ids) == len(pictures.list_all()) == 2


def test_a_picture_which_is_not_complete_is_ignored(tmp_path: Path) -> None:
    pictures = Pictures(tmp_path)
    (tmp_path / "pictures/.2026-06-15T12-00-00Z_ad_hoc.jpg.part").touch()
    assert pictures.list_all() == []


def test_pictures_stop_when_the_disk_is_full(tmp_path: Path) -> None:
    pictures = Pictures(tmp_path)
    with patch.object(Pictures, "free_space", 1024), pytest.raises(DiskFullError):
        pictures.check_free_space()
