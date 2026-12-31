"""The controller, as the website sees it: calling it never blocks the other requests."""

import asyncio
import json
from typing import Any

from radium226.jean_loup.app.common.varlink import interface_name, socket_path

TIMEOUT = 100  # In seconds: a picture can be slow

END_OF_MESSAGE = b"\0"
MAX_REPLY_SIZE = 64 * 1024 * 1024  # In bytes: the list of the pictures becomes long after some years


class ControllerError(Exception):
    """The controller has replied with an error, or hasn't replied."""

    def __init__(self, name: str, reason: str) -> None:
        super().__init__(reason or name)
        self.name = name


async def call_controller(method: str, *, timeout: float = TIMEOUT, **parameters: object) -> dict[str, Any]:  # noqa: ASYNC109
    """Call a method of its varlink interface, with the names of its parameters, and return its reply."""
    request = {"method": f"{interface_name('Controller')}.{method}", "parameters": parameters}
    try:
        async with asyncio.timeout(timeout):
            reply = await _exchange(json.dumps(request).encode())
    except (OSError, EOFError) as error:  # Including the timeout
        raise ControllerError("NotRunning", str(error)) from error

    content = json.loads(reply, object_hook=_without_missing_values)
    reply_parameters = content.get("parameters", {})
    if "error" in content:
        raise ControllerError(content["error"].rpartition(".")[2], reply_parameters.get("reason", ""))
    return reply_parameters


async def _exchange(request: bytes) -> bytes:
    reader, writer = await asyncio.open_unix_connection(socket_path("Controller"), limit=MAX_REPLY_SIZE)
    try:
        writer.write(request + END_OF_MESSAGE)
        await writer.drain()
        return (await reader.readuntil(END_OF_MESSAGE)).removesuffix(END_OF_MESSAGE)
    finally:
        writer.close()


def _without_missing_values(content: dict[str, Any]) -> dict[str, Any]:
    """Remove the optional values which are missing: varlink also allows them to be null."""
    return {name: value for name, value in content.items() if value is not None}
