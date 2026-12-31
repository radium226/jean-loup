import pytest

from radium226.jean_loup.app.common.wifi_card import InvalidNameError, InvalidPasswordError, check_network


@pytest.mark.parametrize("password", ["", "1234567", "é" * 10, "x" * 64, "password\nssid=other"])
def test_wpa2_refuses_some_passwords(password: str) -> None:
    with pytest.raises(InvalidPasswordError):
        check_network("Jean-Loup", password)


@pytest.mark.parametrize("name", ["", "🪴" * 9])
def test_the_name_is_neither_empty_nor_too_long(name: str) -> None:
    with pytest.raises(InvalidNameError):
        check_network(name, "change-me")
