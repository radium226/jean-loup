"""The clock of the machine. The Raspberry Pi has none when it's off, so the one of the PiSugar is used."""

import time
from datetime import datetime
from pathlib import Path

# systemd-timesyncd creates it once it has received the time from the network
SYNCHRONIZED_FILE_PATH = Path("/run/systemd/timesync/synchronized")


class SystemClock:
    def is_synchronized(self) -> bool:
        return SYNCHRONIZED_FILE_PATH.exists()

    def set(self, now: datetime) -> None:
        time.clock_settime(time.CLOCK_REALTIME, now.timestamp())
