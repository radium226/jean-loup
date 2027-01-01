"""What a service writes in the logs of the system."""

import logging
import os
from typing import override

# The levels of syslog, from the most to the least serious
SYSLOG_PRIORITIES = {logging.ERROR: 3, logging.WARNING: 4, logging.INFO: 6}
DEBUG_PRIORITY = 7


class JournalFormatter(logging.Formatter):
    """Starts each line with its level: this is how systemd knows that it's a warning or an error."""

    @override
    def format(self, record: logging.LogRecord) -> str:
        priority = next(
            (priority for level, priority in SYSLOG_PRIORITIES.items() if record.levelno >= level), DEBUG_PRIORITY
        )
        return "\n".join(f"<{priority}>{line}" for line in super().format(record).splitlines())


def configure_logs() -> None:
    handler = logging.StreamHandler()
    if "JOURNAL_STREAM" in os.environ:  # Set by systemd
        handler.setFormatter(JournalFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler])
