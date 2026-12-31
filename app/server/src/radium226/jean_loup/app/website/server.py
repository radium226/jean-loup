from pathlib import Path

import cherrypy

from radium226.jean_loup.app.common.systemd import notify_ready
from radium226.jean_loup.app.website.api import Api

STATIC_FOLDER_PATH = Path(__file__).with_name("static")

ONE_YEAR = 365 * 24 * 60 * 60


def serve(host: str, port: int, data_folder_path: Path) -> None:
    cherrypy.config.update(
        {
            "environment": "production",
            "log.screen": True,
            "server.socket_host": host,
            "server.socket_port": port,
            # The Raspberry Pi Zero 2 W has little memory, and only a few persons use the website
            "server.thread_pool": 6,
        }
    )
    root = cherrypy.Application(None, "")
    root.merge({"/": _static_folder(STATIC_FOLDER_PATH) | {"tools.staticdir.index": "index.html"}})
    # The names of the files say when they were created: they never change
    for name in ("pictures", "thumbnails", "videos"):
        root.merge({f"/{name}": _static_folder(data_folder_path / name) | _kept_by_browsers()})
    cherrypy.tree.graft(root, "")
    cherrypy.tree.mount(Api(), "/api")
    cherrypy.engine.signals.subscribe()  # ty: ignore[missing-attribute]
    cherrypy.engine.start()  # It returns once the port is open
    notify_ready()
    cherrypy.engine.block()


def _static_folder(folder_path: Path) -> dict[str, object]:
    return {"tools.staticdir.on": True, "tools.staticdir.dir": str(folder_path.resolve())}


def _kept_by_browsers() -> dict[str, object]:
    return {"tools.expires.on": True, "tools.expires.secs": ONE_YEAR}
