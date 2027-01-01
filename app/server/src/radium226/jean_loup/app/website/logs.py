"""The logs of the services. They don't come from the controller, so that they also explain why it doesn't work."""

import asyncio
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from radium226.jean_loup.app.common.dates import format_date

SERVICE_NAMES = ("camera", "controller", "pisugar", "website", "wifi-client", "wifi-hotspot")
UNIT_PREFIX = "jean-loup-"
LINE_COUNT = 200

# Of syslog: 4 is a warning, and the smaller ones are errors
WARNING_PRIORITY = 4
DEFAULT_PRIORITY = 6


class LogsError(Exception):
    """The logs can't be read."""


async def read_logs(service_names: Sequence[str]) -> list[dict[str, Any]]:
    """Return the last lines of these services, from the oldest to the newest one."""
    try:
        process = await asyncio.create_subprocess_exec(
            "journalctl",
            "--output=json",
            "--output-fields=MESSAGE,PRIORITY,UNIT,_SYSTEMD_UNIT",
            f"--lines={LINE_COUNT}",
            "--quiet",
            "--no-pager",
            *(f"--unit={UNIT_PREFIX}{name}.service" for name in service_names),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except OSError as error:
        raise LogsError(str(error)) from error
    output, errors = await process.communicate()
    if process.returncode != 0:
        raise LogsError(errors.decode(errors="replace").strip())
    return [parse_line(line) for line in output.splitlines()]


def parse_line(line: bytes) -> dict[str, Any]:
    entry = json.loads(line)
    # UNIT is for what systemd says about a service, like when it starts
    unit_name = entry.get("UNIT") or entry.get("_SYSTEMD_UNIT", "")
    written_at = datetime.fromtimestamp(int(entry["__REALTIME_TIMESTAMP"]) // 1_000_000, UTC)
    return {
        "writtenAt": format_date(written_at),
        "service": unit_name.removeprefix(UNIT_PREFIX).removesuffix(".service"),
        "message": _parse_message(entry.get("MESSAGE")),
        "isProblem": int(entry.get("PRIORITY", DEFAULT_PRIORITY)) <= WARNING_PRIORITY,
    }


def _parse_message(message: str | list[int] | None) -> str:
    """Return the text of a message, which is a list of bytes when it contains special characters."""
    if isinstance(message, list):
        return bytes(message).decode(errors="replace")
    return message or ""
