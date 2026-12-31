import pytest

from radium226.jean_loup.app.hotspot.access_point import (
    HotspotFailedError,
    InvalidPasswordError,
    create_hostapd_config,
)


def test_every_name_is_accepted() -> None:
    config = create_hostapd_config("Jean-Loup 🪴", "change-me")
    assert f"ssid2={'Jean-Loup 🪴'.encode().hex()}\n" in config
    assert "wpa_passphrase=change-me\n" in config


@pytest.mark.parametrize("password", ["", "1234567", "é" * 10, "x" * 64, "password\nssid=other"])
def test_wpa2_refuses_some_passwords(password: str) -> None:
    with pytest.raises(InvalidPasswordError):
        create_hostapd_config("Jean-Loup", password)


@pytest.mark.parametrize("name", ["", "🪴" * 9])
def test_the_name_is_not_too_long(name: str) -> None:
    with pytest.raises(HotspotFailedError):
        create_hostapd_config(name, "change-me")
