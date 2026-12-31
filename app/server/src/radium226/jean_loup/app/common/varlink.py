"""How the services talk to each other: each one listens on a socket which has the name of its interface."""

import os
import re
import signal
import socket
import sys
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import varlink
from varlink import scanner

INTERFACE_PREFIX = "radium226.JeanLoup"


class _Scanner(scanner.Scanner):
    """Accepts all the names of the specification: the library refuses the digits before the first dot."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.patterns["interface-name"] = re.compile(r"[A-Za-z](-*[A-Za-z0-9])*(\.[A-Za-z0-9](-*[A-Za-z0-9])*)+")


# The library has no setting for it
scanner.Scanner = _Scanner  # ty: ignore[invalid-assignment]


def interface_name(service_name: str) -> str:
    return f"{INTERFACE_PREFIX}.{service_name}"


def socket_path(service_name: str) -> Path:
    # The tests have their own folder
    folder_path = Path(os.environ.get("JEAN_LOUP_SOCKETS_FOLDER", "/run/jean-loup"))
    return folder_path / interface_name(service_name)


class ServiceError(varlink.VarlinkError):
    """An error of an interface. The caller receives its name and its parameters."""

    def __init__(self, service_name: str, error_name: str, **parameters: object) -> None:
        super().__init__({"error": f"{interface_name(service_name)}.{error_name}", "parameters": parameters})


def error_name(error: varlink.VarlinkError) -> str:
    """Return the name of an error, without its interface."""
    return str(error.error()).rpartition(".")[2]


def error_reason(error: varlink.VarlinkError) -> str:
    """Return the reason of an error, or its name when it says everything."""
    return (error.parameters() or {}).get("reason") or error_name(error)


def serve(service_name: str, interface_folder_path: Path, implementation: object) -> None:
    """Run a service until it's stopped. Its interface is in a file with the same name, in the given folder."""
    service = varlink.Service(vendor="Jean-Loup", product=service_name, interface_dir=str(interface_folder_path))
    service.interface(interface_name(service_name))(lambda: implementation)

    class RequestHandler(varlink.RequestHandler):
        pass

    RequestHandler.service = service

    # Python then runs what has to be done at the end
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    # systemd gives the socket, so this address is only for the tests
    with _Server(f"unix:{socket_path(service_name)}", RequestHandler) as server:
        server.serve_forever()


def is_disconnected(client: socket.socket) -> bool:
    """Say if the caller has left, for the methods which reply several times."""
    try:
        return client.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT) == b""
    except BlockingIOError:
        return False
    except OSError:
        return True


class _Server(varlink.ThreadingServer):
    # The clients which are still connected don't prevent the service from stopping
    daemon_threads = True
    block_on_close = False


@contextmanager
def connect(service_name: str, timeout: float | None) -> Generator[Any]:
    """Give an object with the methods of a service. Each reply must come before the timeout, in seconds."""
    with connect_to_socket(socket_path(service_name), interface_name(service_name), timeout) as methods:
        yield methods


@contextmanager
def connect_to_socket(path: Path, interface: str, timeout: float | None) -> Generator[Any]:
    """Same as connect, for a service which is not one of ours."""
    client = varlink.Client(f"unix:{path}")
    connection = client.open_connection()
    connection.settimeout(timeout)
    with client.open(interface, connection=connection) as methods:
        yield methods
