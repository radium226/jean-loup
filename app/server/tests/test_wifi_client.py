from pathlib import Path
from unittest.mock import Mock

import pytest

from radium226.jean_loup.app.wifi_client.connection import Connection, State, create_wpa_supplicant_config

FOUND = "wlan0: SME: Trying to authenticate with 02:00:00:00:01:00 (SSID='Home freq=1 MHz' freq=2462 MHz)"
CONNECTED = "wlan0: CTRL-EVENT-CONNECTED - Connection to 02:00:00:00:01:00 completed [id=0 id_str=]"
DISCONNECTED = "wlan0: CTRL-EVENT-DISCONNECTED bssid=02:00:00:00:01:00 reason=3"
WRONG_KEY = 'wlan0: CTRL-EVENT-SSID-TEMP-DISABLED id=0 ssid="Home" auth_failures=1 duration=10 reason=WRONG_KEY'


@pytest.fixture
def connection(tmp_path: Path) -> Connection:
    return Connection("Home", "cucumbers", tmp_path, Mock())


def test_the_connection_is_lost_then_found_again(connection: Connection) -> None:
    states = []
    for line in (FOUND, CONNECTED, DISCONNECTED, FOUND, CONNECTED):
        connection.handle_line(line)
        states.append(connection.state)
    assert states == [State.CONNECTING, State.CONNECTED, State.CONNECTING, State.CONNECTING, State.CONNECTED]
    assert connection.channel == 11


def test_the_password_stays_wrong_until_it_is_accepted(connection: Connection) -> None:
    for line in (FOUND, DISCONNECTED, WRONG_KEY, FOUND, DISCONNECTED):
        connection.handle_line(line)
    assert connection.state is State.WRONG_PASSWORD
    connection.handle_line(CONNECTED)
    assert connection.state is State.CONNECTED


def test_every_name_and_password_are_accepted() -> None:
    config = create_wpa_supplicant_config("Maison 🪴", 'a "quoted" one')
    assert f"ssid={'Maison 🪴'.encode().hex()}\n" in config
    assert 'psk="a "quoted" one"\n' in config
