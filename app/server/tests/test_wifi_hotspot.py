from radium226.jean_loup.app.wifi_hotspot.access_point import create_hostapd_config


def test_every_name_is_accepted() -> None:
    config = create_hostapd_config("Jean-Loup 🪴", "change-me", channel=11)
    assert f"ssid2={'Jean-Loup 🪴'.encode().hex()}\n" in config
    assert "wpa_passphrase=change-me\n" in config
    assert "channel=11\n" in config
