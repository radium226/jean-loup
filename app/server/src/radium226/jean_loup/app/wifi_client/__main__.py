import os
from pathlib import Path

from radium226.jean_loup.app.common.varlink import serve
from radium226.jean_loup.app.wifi_client.service import SERVICE_NAME, WifiClientService

service = WifiClientService(Path(os.environ["RUNTIME_DIRECTORY"]))
try:
    serve(SERVICE_NAME, Path(__file__).parent, service)
finally:
    service.TurnOff()
