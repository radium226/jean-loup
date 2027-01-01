"""The devices which are connected to the hotspot, like the phones."""

import json
import re
from dataclasses import dataclass
from typing import Any

from radium226.jean_loup.app.common.wifi_card import run_command

# A device which tries a wrong password is also a station, but it's not authorized
AUTHORIZED_STATION_PATTERN = re.compile(r"^Station ([0-9a-f:]{17}) .*\n(?:\t.*\n)*?\tauthorized:\s+yes$", re.MULTILINE)


@dataclass(frozen=True)
class Device:
    """It has no address while it's connecting, and some phones never give their name."""

    mac_address: str
    address: str | None = None
    name: str | None = None


def list_devices(interface_name: str) -> list[Device]:
    stations = run_command("iw", "dev", interface_name, "station", "dump")
    network_status = run_command("networkctl", "--json=short", "status", interface_name)
    return find_devices(stations, json.loads(network_status))


def find_devices(stations: str, network_status: dict[str, Any]) -> list[Device]:
    """Put together what the card knows (who is connected), and what networkd knows (the addresses and the names).

    networkd also keeps the addresses of the devices which have left.
    """
    leases = {
        _format_mac_address(lease["HardwareAddress"]): lease
        for lease in network_status.get("DHCPServer", {}).get("Leases", [])
    }
    devices = []
    for mac_address in AUTHORIZED_STATION_PATTERN.findall(stations):
        lease = leases.get(mac_address, {})
        devices.append(Device(mac_address, lease.get("AddressString"), lease.get("Hostname")))
    return devices


def _format_mac_address(mac_address: list[int]) -> str:
    return ":".join(f"{byte:02x}" for byte in mac_address)
