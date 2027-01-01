"""A Wi-Fi network created by hostapd, on its own interface: the machine can also join another network."""

import subprocess
from pathlib import Path
from queue import Empty, Queue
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
from radium226.jean_loup.app.wifi_hotspot.devices import Device, list_devices

INTERFACE_NAME = "ap0"

# The one of jean-loup-wifi-hotspot.network
ADDRESS = "10.42.0.1"

DEFAULT_CHANNEL = 6

START_TIMEOUT = 20  # In seconds


class AccessPoint:
    def __init__(self, name: str, password: str, channel: int | None, folder_path: Path) -> None:
        check_network(name, password)
        self.name = name
        self.config = create_hostapd_config(name, password, channel or DEFAULT_CHANNEL)
        self.config_file_path = folder_path / "hostapd.conf"
        self.process: subprocess.Popen[str] | None = None

    def start(self) -> Self:
        card_name = find_card()
        _delete_interface()  # If the service has crashed
        run_command("iw", "phy", card_name, "interface", "add", INTERFACE_NAME, "type", "__ap")
        try:
            write_config(self.config_file_path, self.config)
            self.process = subprocess.Popen(["hostapd", self.config_file_path], stdout=subprocess.PIPE, text=True)
            _wait_until_enabled(self.process)
        except BaseException:
            self.stop()
            raise
        return self

    def stop(self) -> None:
        if self.process is not None:
            stop_process(self.process)
            self.process = None
        self.config_file_path.unlink(missing_ok=True)
        _delete_interface()

    @property
    def is_running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def list_devices(self) -> list[Device]:
        return list_devices(INTERFACE_NAME)


def create_hostapd_config(name: str, password: str, channel: int) -> str:
    options = {
        "interface": INTERFACE_NAME,
        "driver": "nl80211",
        # In hexadecimal, so that every character is accepted
        "ssid2": name.encode().hex(),
        "utf8_ssid": 1,
        "hw_mode": "g",
        "channel": channel,
        "wpa": 2,
        "wpa_key_mgmt": "WPA-PSK",
        "rsn_pairwise": "CCMP",
        "wpa_passphrase": password,
    }
    return "".join(f"{key}={value}\n" for key, value in options.items())


def _wait_until_enabled(process: subprocess.Popen[str]) -> None:
    lines: Queue[str | None] = Queue()
    Thread(target=_send_lines, args=(process, lines), daemon=True).start()
    last_line = "hostapd has stopped"
    try:
        while (line := lines.get(timeout=START_TIMEOUT)) is not None:
            if "AP-ENABLED" in line:
                return
            last_line = line
    except Empty:
        last_line = f"hostapd is not ready after {START_TIMEOUT} seconds"
    raise CommandFailedError(last_line)


def _send_lines(process: subprocess.Popen[str], lines: Queue[str | None]) -> None:
    for line in read_lines(process):
        lines.put(line)
    lines.put(None)


def _delete_interface() -> None:
    if Path("/sys/class/net", INTERFACE_NAME).exists():
        run_command("iw", "dev", INTERFACE_NAME, "del")
