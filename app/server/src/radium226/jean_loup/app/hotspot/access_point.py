"""A Wi-Fi network created by hostapd, on its own interface: the machine can stay connected to another network."""

import re
import subprocess
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from typing import Self

INTERFACE_NAME = "ap0"

# The one of jean-loup-hotspot.network
ADDRESS = "10.42.0.1"

START_TIMEOUT = 20  # In seconds

WIFI_CARDS_FOLDER_PATH = Path("/sys/class/ieee80211")

# The printable characters of ASCII
PASSWORD_PATTERN = re.compile(r"[ -~]{8,63}")
LONGEST_NAME = 32  # In bytes


class NoWifiError(Exception):
    pass


class InvalidPasswordError(Exception):
    pass


class HotspotFailedError(Exception):
    pass


class AccessPoint:
    def __init__(self, name: str, password: str, folder_path: Path) -> None:
        self.name = name
        self.config = create_hostapd_config(name, password)
        self.config_file_path = folder_path / "hostapd.conf"
        self.process: subprocess.Popen[str] | None = None

    def start(self) -> Self:
        card_name = _find_wifi_card()
        _delete_interface()  # If the service has crashed
        _run("iw", "phy", card_name, "interface", "add", INTERFACE_NAME, "type", "__ap")
        try:
            self.config_file_path.touch(mode=0o600)
            self.config_file_path.write_text(self.config)
            self.process = subprocess.Popen(["hostapd", self.config_file_path], stdout=subprocess.PIPE, text=True)
            _wait_until_enabled(self.process)
        except BaseException:
            self.stop()
            raise
        return self

    def stop(self) -> None:
        if self.process is not None:
            self.process.terminate()
            self.process.wait()
            self.process = None
        self.config_file_path.unlink(missing_ok=True)
        _delete_interface()

    @property
    def is_running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    @property
    def client_count(self) -> int:
        return _run("iw", "dev", INTERFACE_NAME, "station", "dump").count("Station ")


def create_hostapd_config(name: str, password: str) -> str:
    if not PASSWORD_PATTERN.fullmatch(password):
        raise InvalidPasswordError
    if not 1 <= len(name.encode()) <= LONGEST_NAME:
        raise HotspotFailedError(f"The name must have between 1 and {LONGEST_NAME} characters")
    options = {
        "interface": INTERFACE_NAME,
        "driver": "nl80211",
        # In hexadecimal, so that every character is accepted
        "ssid2": name.encode().hex(),
        "utf8_ssid": 1,
        "hw_mode": "g",
        "channel": 6,
        "wpa": 2,
        "wpa_key_mgmt": "WPA-PSK",
        "rsn_pairwise": "CCMP",
        "wpa_passphrase": password,
    }
    return "".join(f"{key}={value}\n" for key, value in options.items())


def _find_wifi_card() -> str:
    card_names = sorted(path.name for path in WIFI_CARDS_FOLDER_PATH.glob("*"))
    if not card_names:
        raise NoWifiError
    return card_names[0]


def _wait_until_enabled(process: subprocess.Popen[str]) -> None:
    lines: Queue[str | None] = Queue()
    Thread(target=_read_lines, args=(process, lines), daemon=True).start()
    last_line = "hostapd has stopped"
    try:
        while (line := lines.get(timeout=START_TIMEOUT)) is not None:
            if "AP-ENABLED" in line:
                return
            last_line = line
    except Empty:
        last_line = f"hostapd is not ready after {START_TIMEOUT} seconds"
    raise HotspotFailedError(last_line)


def _read_lines(process: subprocess.Popen[str], lines: "Queue[str | None]") -> None:
    """Read everything until the end, because hostapd would stop if nobody did. The logs also contain it."""
    if process.stdout is not None:
        for line in process.stdout:
            print(line, end="", flush=True)  # noqa: T201
            lines.put(line.strip())
    lines.put(None)


def _delete_interface() -> None:
    if Path("/sys/class/net", INTERFACE_NAME).exists():
        _run("iw", "dev", INTERFACE_NAME, "del")


def _run(*command: str) -> str:
    process = subprocess.run(command, capture_output=True, text=True, check=False)
    if process.returncode != 0:
        raise HotspotFailedError(process.stderr.strip() or f"{command[0]} has failed")
    return process.stdout
