"""The API of the website. Except for the logs, the names are the ones of the varlink interface of the controller."""

import json
from http import HTTPStatus
from pathlib import Path
from typing import Any

from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from radium226.jean_loup.app.website.controller import ControllerError, call_controller
from radium226.jean_loup.app.website.logs import SERVICE_NAMES, LogsError, read_logs

VIDEO_TIMEOUT = 60 * 60  # In seconds
EVENT_COUNT = 200  # At a time

# The other errors are the fault of who uses the website
STATUSES = {
    "CameraFailed": HTTPStatus.BAD_GATEWAY,
    "DiskFull": HTTPStatus.INSUFFICIENT_STORAGE,
    "NoPicture": HTTPStatus.NOT_FOUND,
    "NotRunning": HTTPStatus.SERVICE_UNAVAILABLE,
    "WifiHotspotFailed": HTTPStatus.BAD_GATEWAY,
    "VideoFailed": HTTPStatus.INTERNAL_SERVER_ERROR,
    "PowerOffFailed": HTTPStatus.BAD_GATEWAY,
    "PisugarFailed": HTTPStatus.BAD_GATEWAY,
    "FirmwareUpdateRefused": HTTPStatus.CONFLICT,
}


class ApiResponse(JSONResponse):
    """What the browsers never keep, because the machine changes all the time."""

    def __init__(self, content: object, status_code: int = HTTPStatus.OK) -> None:
        super().__init__(content, status_code, headers={"Cache-Control": "no-store"})


async def get_status(_: Request) -> ApiResponse:
    return ApiResponse(await call_controller("GetStatus"))


async def get_camera_status(_: Request) -> ApiResponse:
    return ApiResponse(await call_controller("GetCameraStatus"))


async def list_pictures(_: Request) -> ApiResponse:
    reply = await call_controller("ListPictures")
    return ApiResponse([_with_addresses(picture) for picture in reply["pictures"]])


async def take_picture(request: Request) -> ApiResponse:
    await _read_content(request)
    reply = await call_controller("TakePicture")
    return ApiResponse(_with_addresses(reply["picture"]))


async def generate_video(request: Request) -> ApiResponse:
    await _read_content(request)
    reply = await call_controller("GenerateVideo", timeout=VIDEO_TIMEOUT)
    return ApiResponse({"url": f"/videos/{Path(reply['path']).name}"})


async def get_time_lapse(_: Request) -> ApiResponse:
    reply = await call_controller("GetTimeLapse")
    return ApiResponse(reply["timeLapse"])


async def set_time_lapse(request: Request) -> ApiResponse:
    time_lapse = await _read_content(request, "enabled", "intervalInMinutes", optional_names=("firstPictureAt",))
    reply = await call_controller("SetTimeLapse", **time_lapse)
    return ApiResponse(reply["timeLapse"])


async def get_wifi_hotspot(_: Request) -> ApiResponse:
    reply = await call_controller("GetWifiHotspot")
    return ApiResponse(reply["wifiHotspot"])


async def set_wifi_hotspot(request: Request) -> ApiResponse:
    wifi_hotspot = await _read_content(request, "enabled", "name", optional_names=("password",))
    reply = await call_controller("SetWifiHotspot", **wifi_hotspot)
    return ApiResponse(reply["wifiHotspot"])


async def list_wifi_hotspot_devices(_: Request) -> ApiResponse:
    reply = await call_controller("ListWifiHotspotDevices")
    return ApiResponse(reply["devices"])


async def get_wifi_client(_: Request) -> ApiResponse:
    reply = await call_controller("GetWifiClient")
    return ApiResponse(reply["wifiClient"])


async def set_wifi_client(request: Request) -> ApiResponse:
    wifi_client = await _read_content(request, "enabled", "name", optional_names=("password",))
    reply = await call_controller("SetWifiClient", **wifi_client)
    return ApiResponse(reply["wifiClient"])


async def get_logs(request: Request) -> ApiResponse:
    """Return the logs of one service, or of all of them."""
    service_name = request.query_params.get("service")
    if service_name is not None and service_name not in SERVICE_NAMES:
        raise HTTPException(HTTPStatus.BAD_REQUEST, f"The service has to be one of: {', '.join(SERVICE_NAMES)}")
    try:
        return ApiResponse(await read_logs([service_name] if service_name else SERVICE_NAMES))
    except LogsError as error:
        return ApiResponse({"error": "LogsFailed", "reason": str(error)}, HTTPStatus.INTERNAL_SERVER_ERROR)


async def get_pisugar_firmware(_: Request) -> ApiResponse:
    return ApiResponse(await call_controller("GetPisugarFirmware"))


async def update_pisugar_firmware(request: Request) -> ApiResponse:
    """Only start it: then the progress is in get_pisugar_firmware."""
    await _read_content(request)
    return ApiResponse(await call_controller("UpdatePisugarFirmware"))


async def list_events(request: Request) -> ApiResponse:
    """Return the latest events, or the ones which are just before the given one."""
    before = request.query_params.get("before")
    if before is not None and not before.isdecimal():
        raise HTTPException(HTTPStatus.BAD_REQUEST, "An event is identified by a number")
    reply = await call_controller("ListEvents", limit=EVENT_COUNT, before=int(before) if before else None)
    return ApiResponse(reply["events"])


async def power_off(request: Request) -> ApiResponse:
    await _read_content(request)
    return ApiResponse(await call_controller("PowerOff"))


async def reply_with_error(_: Request, error: Exception) -> ApiResponse:
    """Reply when the controller hasn't done what was asked."""
    if not isinstance(error, ControllerError):
        raise error
    status = STATUSES.get(error.name, HTTPStatus.BAD_REQUEST)
    return ApiResponse({"error": error.name, "reason": str(error)}, status)


ROUTES = [
    Route("/status", get_status, methods=["GET"]),
    Route("/camera", get_camera_status, methods=["GET"]),
    Route("/pictures", list_pictures, methods=["GET"]),
    Route("/pictures", take_picture, methods=["POST"]),
    Route("/video", generate_video, methods=["POST"]),
    Route("/time-lapse", get_time_lapse, methods=["GET"]),
    Route("/time-lapse", set_time_lapse, methods=["PUT"]),
    Route("/wifi-hotspot", get_wifi_hotspot, methods=["GET"]),
    Route("/wifi-hotspot", set_wifi_hotspot, methods=["PUT"]),
    Route("/wifi-hotspot/devices", list_wifi_hotspot_devices, methods=["GET"]),
    Route("/wifi-client", get_wifi_client, methods=["GET"]),
    Route("/wifi-client", set_wifi_client, methods=["PUT"]),
    Route("/logs", get_logs, methods=["GET"]),
    Route("/pisugar-firmware", get_pisugar_firmware, methods=["GET"]),
    Route("/pisugar-firmware/update", update_pisugar_firmware, methods=["POST"]),
    Route("/events", list_events, methods=["GET"]),
    Route("/power-off", power_off, methods=["POST"]),
]


async def _read_content(request: Request, *names: str, optional_names: tuple[str, ...] = ()) -> dict[str, Any]:
    """Read the JSON object of a request, which has to contain these names and nothing else."""
    # A page of another website can't send this type without asking first, so it can't use the machine
    if request.headers.get("Content-Type") != "application/json":
        raise HTTPException(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "The request is not in JSON")
    try:
        content = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise HTTPException(HTTPStatus.BAD_REQUEST, str(error)) from error
    if not isinstance(content, dict) or not set(names) <= content.keys() <= {*names, *optional_names}:
        raise HTTPException(HTTPStatus.BAD_REQUEST, f"The request has to contain: {', '.join(names) or 'nothing'}")
    return content


def _with_addresses(picture: dict[str, Any]) -> dict[str, Any]:
    """Replace the paths of the files, which only mean something on the machine."""
    return {
        "id": picture["id"],
        "takenAt": picture["takenAt"],
        "intent": picture["intent"],
        "url": f"/pictures/{Path(picture['path']).name}",
        "thumbnailUrl": f"/thumbnails/{Path(picture['thumbnailPath']).name}",
    }
