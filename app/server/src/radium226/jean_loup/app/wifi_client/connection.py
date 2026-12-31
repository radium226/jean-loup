"""The connection to a Wi-Fi network, which wpa_supplicant finds and joins again each time it's lost."""

import json
import re
import subprocess
from collections.abc import Callable
from enum import StrEnum
from pathlib import Path
from threading import Thread
from typing import Self

from radium226.jean_loup.app.common.wifi_card import (
    CommandFailedError,
    check_network,
    find_card,
    read_lines,
    run_command,
    stop_process,
    write_config,
)

INTERFACES_FOLDER_PATH = Path("/sys/class/net")

# In MHz, for the channels 1 to 11. The hotspot has to use the same channel, and it's not allowed on the other ones in
# some countries
FIRST_FREQUENCY = 2412
CHANNEL_WIDTH = 5
FREQUENCIES = [FIRST_FREQUENCY + CHANNEL_WIDTH * index for index in range(11)]

# What wpa_supplicant says
NETWORK_FOUND_PATTERN = re.compile(r"Trying to (?:authenticate|associate) with .* freq=(\d+) MHz")
CONNECTED = "CTRL-EVENT-CONNECTED"
DISCONNECTED = "CTRL-EVENT-DISCONNECTED"
WRONG_PASSWORD = "reason=WRONG_KEY"  # noqa: S105


class State(StrEnum):
    OFF = "off"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    WRONG_PASSWORD = "wrong_password"  # noqa: S105


class Connection:
    def __init__(self, name: str, password: str, folder_path: Path, on_change: Callable[[], None]) -> None:
        check_network(name, password)
        self.name = name
        self.state = State.CONNECTING
        self.channel: int | None = None
        self.config = create_wpa_supplicant_config(name, password)
        self.config_file_path = folder_path / "wpa_supplicant.conf"
        self.on_change = on_change
        self.interface_name = ""
        self.process: subprocess.Popen[str] | None = None

    def start(self) -> Self:
        self.interface_name = _find_interface(find_card())
        write_config(self.config_file_path, self.config)
        command = ["wpa_supplicant", "-D", "nl80211", "-i", self.interface_name, "-c", self.config_file_path]
        self.process = subprocess.Popen(command, stdout=subprocess.PIPE, text=True)
        Thread(target=self._follow, args=(self.process,), daemon=True).start()
        return self

    def stop(self) -> None:
        if self.process is not None:
            stop_process(self.process)
            self.process = None
        self.config_file_path.unlink(missing_ok=True)

    @property
    def address(self) -> str | None:
        """The one given by the network, a moment after the connection."""
        if self.state is not State.CONNECTED:
            return None
        interfaces = json.loads(run_command("ip", "-json", "-4", "address", "show", "dev", self.interface_name))
        addresses = [address for interface in interfaces for address in interface.get("addr_info", [])]
        return next((address["local"] for address in addresses if address["scope"] == "global"), None)

    def handle_line(self, line: str) -> None:
        """Update the state with what wpa_supplicant has just said."""
        if match := NETWORK_FOUND_PATTERN.search(line):
            self.channel = (int(match[1]) - FIRST_FREQUENCY) // CHANNEL_WIDTH + 1
        elif CONNECTED in line:
            self.state = State.CONNECTED
        elif WRONG_PASSWORD in line:
            self.state = State.WRONG_PASSWORD
        elif DISCONNECTED in line and self.state is State.CONNECTED:
            self.state = State.CONNECTING
        else:
            return
        self.on_change()

    def _follow(self, process: subprocess.Popen[str]) -> None:
        for line in read_lines(process):
            self.handle_line(line)
        self.state = State.OFF
        self.on_change()


def create_wpa_supplicant_config(name: str, password: str) -> str:
    frequencies = " ".join(str(frequency) for frequency in FREQUENCIES)
    options = {
        # In hexadecimal, so that every character is accepted
        "ssid": name.encode().hex(),
        # Even when the network hides its name
        "scan_ssid": 1,
        # WPA2 or WPA3
        "key_mgmt": "WPA-PSK WPA-PSK-SHA256 SAE",
        "ieee80211w": 1,
        "psk": f'"{password}"',
        "scan_freq": frequencies,
        "freq_list": frequencies,
    }
    lines = "".join(f"    {key}={value}\n" for key, value in options.items())
    return f"network={{\n{lines}}}\n"


def _find_interface(card_name: str) -> str:
    """Return the interface that the kernel creates for each card. The one of the hotspot is not of the same type."""
    for card_name_file_path in sorted(INTERFACES_FOLDER_PATH.glob("*/phy80211/name")):
        interface_name = card_name_file_path.parts[-3]
        if card_name_file_path.read_text().strip() == card_name and _is_station(interface_name):
            return interface_name
    raise CommandFailedError(f"{card_name} has no interface")


def _is_station(interface_name: str) -> bool:
    return "type managed" in run_command("iw", "dev", interface_name, "info")
