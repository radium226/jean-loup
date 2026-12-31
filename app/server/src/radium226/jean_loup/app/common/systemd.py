"""What a service says to systemd, when its type is notify."""

import os
import socket


def notify_ready() -> None:
    """Say that the service is really started. Nothing is done when it's not started by systemd."""
    address = os.environ.get("NOTIFY_SOCKET")
    if not address:
        return
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
        # An abstract address starts with a null character, which is written @
        client.connect(address.replace("@", "\0", 1) if address.startswith("@") else address)
        client.sendall(b"READY=1")
