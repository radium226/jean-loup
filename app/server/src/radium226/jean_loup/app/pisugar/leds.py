"""Shows on the LEDs of the PiSugar what has been done with its buttons."""

import time
from collections.abc import Callable, Iterator
from enum import StrEnum
from itertools import cycle
from threading import Thread

from radium226.jean_loup.app.common.varlink import ServiceError

# The first LED is the lowest bit
NONE = 0b0000
ALL = 0b1111
MIDDLE = 0b0110

# In seconds. The PiSugar also uses its LEDs for the battery, so they have to be written again
REFRESH_PERIOD = 0.1


class Signal(StrEnum):
    SEEN = "seen"
    DONE = "done"
    STARTED = "started"
    STOPPED = "stopped"
    POWERING_OFF = "powering_off"
    FAILED = "failed"


def list_steps(signal: Signal) -> Iterator[tuple[int, float]]:
    """Give the LEDs which are on, and for how many seconds."""
    match signal:
        case Signal.SEEN:
            return iter([(ALL, 0.3)])
        case Signal.DONE:
            return iter([(ALL, 1)])
        case Signal.STARTED:
            return iter([(0b0001, 0.25), (0b0011, 0.25), (0b0111, 0.25), (ALL, 0.75)])
        case Signal.STOPPED:
            return iter([(ALL, 0.5), (0b0111, 0.25), (0b0011, 0.25), (0b0001, 0.25)])
        case Signal.POWERING_OFF:
            return cycle([(MIDDLE, 0.3), (NONE, 0.3)])  # Until the service stops
        case Signal.FAILED:
            return iter([(ALL, 0.1), (NONE, 0.1)] * 5)


class Leds:
    def __init__(self, write: Callable[[int], None]) -> None:
        self.write = write
        self.last_signal_id = object()

    def show(self, signal: Signal) -> None:
        """Show it in the background, instead of the previous one."""
        signal_id = object()
        self.last_signal_id = signal_id
        Thread(target=self._play, args=(signal, signal_id), daemon=True).start()

    def _play(self, signal: Signal, signal_id: object) -> None:
        try:
            for leds, duration in list_steps(signal):
                end = time.monotonic() + duration
                while (remaining := end - time.monotonic()) > 0:
                    if self.last_signal_id is not signal_id:
                        return
                    self.write(leds)
                    time.sleep(min(REFRESH_PERIOD, remaining))
            if self.last_signal_id is signal_id:
                self.write(NONE)
        except ServiceError:
            pass  # It's only a confirmation: the PiSugar doesn't respond anymore
