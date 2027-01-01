import socket
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from starlette.applications import Starlette
from starlette.responses import Response
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from radium226.jean_loup.app.common.systemd import notify_ready
from radium226.jean_loup.app.website.api import ROUTES, reply_with_error
from radium226.jean_loup.app.website.controller import ControllerError

UI_FOLDER_PATH = Path(__file__).with_name("static")

# For the files whose name changes with their content
KEPT_ONE_YEAR = "public, max-age=31536000, immutable"
# The browsers ask if the file has changed before they use the one they have kept
ALWAYS_CHECKED = "no-cache"

STOP_TIMEOUT = 5  # In seconds, for the requests which are not finished


class CachedFiles(StaticFiles):
    """The files of a folder, which can be created later, with how long the browsers keep them."""

    def __init__(self, folder_path: Path, cache_control: str, *, html: bool = False) -> None:
        super().__init__(directory=folder_path, html=html, check_dir=False)
        self.cache_control = cache_control

    def file_response(self, *args: Any, **kwargs: Any) -> Response:  # noqa: ANN401
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = self.cache_control
        return response


def create_app(data_folder_path: Path) -> Starlette:
    return Starlette(
        routes=[
            Mount("/api", routes=ROUTES),
            *(
                Mount(f"/{name}", CachedFiles(data_folder_path / name, KEPT_ONE_YEAR))
                for name in ("pictures", "thumbnails", "videos")
            ),
            Mount("/assets", CachedFiles(UI_FOLDER_PATH / "assets", KEPT_ONE_YEAR)),
            Mount("/", CachedFiles(UI_FOLDER_PATH, ALWAYS_CHECKED, html=True)),
        ],
        exception_handlers={ControllerError: reply_with_error},
        lifespan=_lifespan,
    )


def serve(hosts: Sequence[str], port: int, data_folder_path: Path) -> None:
    config = uvicorn.Config(
        create_app(data_folder_path),
        timeout_graceful_shutdown=STOP_TIMEOUT,
        access_log=False,  # The pages ask for the status and the logs all the time, which would hide the other lines
    )
    uvicorn.Server(config).run(sockets=[open_port(host, port) for host in hosts])


def open_port(host: str, port: int) -> socket.socket:
    """Open the port. With an IPv6 address like ::, it also accepts IPv4, which asyncio doesn't do by itself."""
    if ":" in host:
        return socket.create_server((host, port), family=socket.AF_INET6, dualstack_ipv6=True)
    return socket.create_server((host, port))


@asynccontextmanager
async def _lifespan(_: Starlette) -> AsyncGenerator[None]:
    notify_ready()  # The port is already open: the first requests wait until uvicorn accepts them
    yield
