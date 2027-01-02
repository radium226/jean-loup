"""Only says that the boot is finished, in the folder given as an argument. It can't power off anything."""

import sys
from pathlib import Path

import varlink

# Accepts the names of systemd
from radium226.jean_loup.app.common import varlink as _  # noqa: F401

INTERFACE = "io.systemd.Manager"


class FakeManager:
    def Describe(self) -> dict[str, object]:
        return {"runtime": {"SystemState": "running"}}


def main(folder_path: Path) -> None:
    service = varlink.Service(vendor="Jean-Loup", product="systemd", interface_dir=str(Path(__file__).parent))
    service.interface(INTERFACE)(FakeManager)

    class RequestHandler(varlink.RequestHandler):
        pass

    RequestHandler.service = service
    with varlink.ThreadingServer(f"unix:{folder_path / INTERFACE}", RequestHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
