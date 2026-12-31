"""How the Wi-Fi hotspot and the Wi-Fi client share the card."""

from unittest.mock import Mock, call

import pytest

from radium226.jean_loup.app.controller.clients import ServiceFailedError, WifiClient, WifiClientStatus, WifiHotspot
from radium226.jean_loup.app.controller.networks import Networks
from radium226.jean_loup.app.controller.settings import NetworkSettings

WIFI_HOTSPOT = NetworkSettings(enabled=True, name="Jean-Loup", password="tomatoes")  # noqa: S106
WIFI_CLIENT = NetworkSettings(enabled=True, name="Home", password="cucumbers")  # noqa: S106


@pytest.fixture
def networks() -> Networks:
    networks = Networks(Mock(spec=WifiHotspot), Mock(spec=WifiClient))
    networks.wifi_hotspot_settings = WIFI_HOTSPOT
    networks.wifi_client_settings = WIFI_CLIENT
    return networks


def turn_on_wifi_hotspot(networks: Networks) -> Mock:
    assert isinstance(networks.wifi_hotspot.turn_on, Mock)
    return networks.wifi_hotspot.turn_on


def test_the_wifi_hotspot_follows_the_channel_of_the_wifi_client(networks: Networks) -> None:
    assert networks.apply()
    networks.handle_wifi_client_status(WifiClientStatus("connecting", channel=11))
    assert networks.apply()
    # Then, it doesn't restart for nothing
    for status in (
        WifiClientStatus("connected", "192.168.1.50", 11),
        WifiClientStatus("connecting"),
        WifiClientStatus(),
    ):
        networks.handle_wifi_client_status(status)
        assert networks.apply()
    assert turn_on_wifi_hotspot(networks).call_args_list == [call(WIFI_HOTSPOT, None), call(WIFI_HOTSPOT, 11)]


def test_the_wifi_hotspot_is_on_even_if_the_wifi_client_fails(networks: Networks) -> None:
    turn_on_wifi_client = networks.wifi_client.turn_on
    assert isinstance(turn_on_wifi_client, Mock)
    turn_on_wifi_client.side_effect = ServiceFailedError("NoWifiCard", "")
    assert not networks.apply()
    turn_on_wifi_hotspot(networks).assert_called_once_with(WIFI_HOTSPOT, None)

    turn_on_wifi_client.side_effect = None
    assert networks.apply()
    turn_on_wifi_hotspot(networks).assert_called_once()


def test_both_are_turned_off(networks: Networks) -> None:
    networks.apply()
    networks.wifi_hotspot_settings = NetworkSettings()
    networks.wifi_client_settings = NetworkSettings()
    assert networks.apply()
    for turn_off in (networks.wifi_hotspot.turn_off, networks.wifi_client.turn_off):
        assert isinstance(turn_off, Mock)
        turn_off.assert_called_once_with()
