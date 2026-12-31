"""The API of the website. The names are the ones of the varlink interface of the controller."""

import json
from collections.abc import Callable, Generator
from contextlib import contextmanager
from http import HTTPStatus
from pathlib import Path
from typing import Any

import cherrypy
import varlink

from radium226.jean_loup.app.common.varlink import connect, error_name, error_reason

TIMEOUT = 100  # In seconds: a picture can be slow
VIDEO_TIMEOUT = 60 * 60

# The errors which are not the fault of who uses the website
STATUSES = {
    "CameraFailed": HTTPStatus.BAD_GATEWAY,
    "DiskFull": HTTPStatus.INSUFFICIENT_STORAGE,
    "NoPicture": HTTPStatus.NOT_FOUND,
    "VideoFailed": HTTPStatus.INTERNAL_SERVER_ERROR,
    "PowerOffFailed": HTTPStatus.BAD_GATEWAY,
}


class ApiError(Exception):
    def __init__(self, status: HTTPStatus, name: str, reason: str) -> None:
        super().__init__(reason)
        self.status = status
        self.content = {"error": name, "reason": reason}


def get_status() -> object:
    with _controller() as controller:
        return controller.GetStatus()


def list_pictures() -> object:
    with _controller() as controller:
        return [_with_addresses(picture) for picture in controller.ListPictures()["pictures"]]


def take_picture() -> object:
    with _controller() as controller:
        return _with_addresses(controller.TakePicture()["picture"])


def generate_video() -> object:
    with _controller(VIDEO_TIMEOUT) as controller:
        return {"url": f"/videos/{Path(controller.GenerateVideo()['path']).name}"}


def get_time_lapse() -> object:
    with _controller() as controller:
        return controller.GetTimeLapse()["timeLapse"]


def set_time_lapse(enabled: object, intervalInMinutes: object, firstPictureAt: object = None) -> object:  # noqa: N803
    with _controller() as controller:
        return controller.SetTimeLapse(enabled, intervalInMinutes, firstPictureAt)["timeLapse"]


def get_hotspot() -> object:
    with _controller() as controller:
        return controller.GetHotspot()["hotspot"]


def set_hotspot(enabled: object, name: object, password: object) -> object:
    with _controller() as controller:
        controller.SetHotspot({"enabled": enabled, "name": name, "password": password})
        return controller.GetHotspot()["hotspot"]


def power_off() -> object:
    with _controller() as controller:
        controller.PowerOff()
        return {}


ENDPOINTS: dict[tuple[str, str], Callable[..., object]] = {
    ("GET", "status"): get_status,
    ("GET", "pictures"): list_pictures,
    ("POST", "pictures"): take_picture,
    ("POST", "video"): generate_video,
    ("GET", "time-lapse"): get_time_lapse,
    ("PUT", "time-lapse"): set_time_lapse,
    ("GET", "hotspot"): get_hotspot,
    ("PUT", "hotspot"): set_hotspot,
    ("POST", "power-off"): power_off,
}


class Api:
    @cherrypy.expose
    def default(self, *path: str) -> bytes:
        cherrypy.response.headers["Content-Type"] = "application/json"
        cherrypy.response.headers["Cache-Control"] = "no-store"
        try:
            content = _call_endpoint("/".join(path))
        except ApiError as error:
            cherrypy.response.status = error.status.value
            content = error.content
        return json.dumps(content).encode()


def _call_endpoint(path: str) -> object:
    method = cherrypy.request.method
    endpoint = ENDPOINTS.get((method, path))
    if endpoint is None:
        raise ApiError(HTTPStatus.NOT_FOUND, "NotFound", f"{method} {path} doesn't exist")
    if method == "GET":
        return endpoint()
    # A page of another website can't send this type without asking first, so it can't use the machine
    if cherrypy.request.headers.get("Content-Type") != "application/json":
        raise ApiError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "NotJson", "The request is not in JSON")
    try:
        return endpoint(**json.loads(cherrypy.request.body.read()))
    except (ValueError, TypeError) as error:
        raise ApiError(HTTPStatus.BAD_REQUEST, "InvalidRequest", str(error)) from error


def _with_addresses(picture: dict[str, Any]) -> dict[str, Any]:
    """Replace the paths of the files, which only mean something on the machine."""
    return {
        "id": picture["id"],
        "takenAt": picture["takenAt"],
        "intent": picture["intent"],
        "url": f"/pictures/{Path(picture['path']).name}",
        "thumbnailUrl": f"/thumbnails/{Path(picture['thumbnailPath']).name}",
    }


@contextmanager
def _controller(timeout: float = TIMEOUT) -> Generator[Any]:
    try:
        with connect("Controller", timeout) as controller:
            yield controller
    except varlink.VarlinkError as error:
        name = error_name(error)
        raise ApiError(STATUSES.get(name, HTTPStatus.BAD_REQUEST), name, error_reason(error)) from error
    except OSError as error:
        raise ApiError(HTTPStatus.SERVICE_UNAVAILABLE, "NotRunning", str(error)) from error
