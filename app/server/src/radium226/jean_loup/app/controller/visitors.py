"""Finds out which devices join and leave the hotspot, as nothing tells it to the controller."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta

from radium226.jean_loup.app.controller.clients import Device

# A device first has no address and no name
LONGEST_ARRIVAL = timedelta(seconds=30)

# The devices also leave for a moment: when they sleep, or when the hotspot changes its channel
SHORTEST_ABSENCE = timedelta(minutes=1)


@dataclass
class Visitor:
    device: Device
    arrived_at: datetime
    seen_at: datetime
    is_announced: bool = False


@dataclass(frozen=True)
class Move:
    device: Device
    happened_at: datetime
    is_connected: bool


class Visitors:
    def __init__(self) -> None:
        self.visitors: dict[str, Visitor] = {}

    def update(self, devices: Iterable[Device], now: datetime) -> Iterator[Move]:
        """Compare the devices which are connected with the ones of the last time."""
        for device in devices:
            visitor = self.visitors.setdefault(device.mac_address, Visitor(device, now, now))
            visitor.device, visitor.seen_at = device, now
            is_known = device.address is not None and device.name is not None
            # Some of them never give their name
            if not visitor.is_announced and (
                is_known or not timedelta(0) <= now - visitor.arrived_at < LONGEST_ARRIVAL
            ):
                visitor.is_announced = True
                yield Move(device, visitor.arrived_at, is_connected=True)
        for mac_address, visitor in list(self.visitors.items()):
            # The clock can also be changed in the meantime
            if not timedelta(0) <= now - visitor.seen_at < SHORTEST_ABSENCE:
                del self.visitors[mac_address]
                if visitor.is_announced:
                    yield Move(visitor.device, visitor.seen_at, is_connected=False)
