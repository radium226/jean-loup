from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timedelta

from radium226.jean_loup.app.common.dates import format_date, parse_date
from radium226.jean_loup.app.common.varlink import ServiceError
from radium226.jean_loup.app.common.wifi_card import InvalidNameError, InvalidPasswordError
from radium226.jean_loup.app.controller.clients import Device, ServiceFailedError
from radium226.jean_loup.app.controller.controller import (
    Controller,
    InvalidTimeLapseError,
    NoPictureError,
)
from radium226.jean_loup.app.controller.pictures import DiskFullError, Picture
from radium226.jean_loup.app.controller.schedule import TimeLapse
from radium226.jean_loup.app.controller.settings import NetworkSettings
from radium226.jean_loup.app.controller.video import VideoFailedError

SERVICE_NAME = "Controller"

type Reply = dict[str, object]


class ControllerService:
    """Gives the controller its varlink interface."""

    def __init__(self, controller: Controller) -> None:
        self.controller = controller

    def TakePicture(self) -> Reply:
        with _errors_of_interface("CameraFailed"):
            return {"picture": _format_picture(self.controller.take_picture())}

    def ListPictures(self) -> Reply:
        return {"pictures": [_format_picture(picture) for picture in self.controller.pictures.list_all()]}

    def GetTimeLapse(self) -> Reply:
        return {"timeLapse": _format_time_lapse(self.controller.settings.time_lapse)}

    def SetTimeLapse(self, enabled: bool, intervalInMinutes: int, firstPictureAt: str | None) -> Reply:  # noqa: FBT001
        with _errors_of_interface():
            time_lapse = self.controller.set_time_lapse(
                enabled=enabled,
                interval=_parse_interval(intervalInMinutes),
                first_picture_at=_parse_first_picture_at(firstPictureAt),
            )
        return {"timeLapse": _format_time_lapse(time_lapse)}

    def GetWifiHotspot(self) -> Reply:
        return {"wifiHotspot": _format_network(self.controller.settings.wifi_hotspot)}

    def SetWifiHotspot(self, enabled: bool, name: str, password: str | None) -> Reply:  # noqa: FBT001
        with _errors_of_interface():
            wifi_hotspot = self.controller.set_wifi_hotspot(enabled=enabled, name=name, password=password)
        return {"wifiHotspot": _format_network(wifi_hotspot)}

    def ListWifiHotspotDevices(self) -> Reply:
        with _errors_of_interface("WifiHotspotFailed"):
            devices = self.controller.list_wifi_hotspot_devices()
        return {"devices": [_format_device(device) for device in devices]}

    def GetWifiClient(self) -> Reply:
        return {"wifiClient": _format_network(self.controller.settings.wifi_client)}

    def SetWifiClient(self, enabled: bool, name: str, password: str | None) -> Reply:  # noqa: FBT001
        with _errors_of_interface():
            wifi_client = self.controller.set_wifi_client(enabled=enabled, name=name, password=password)
        return {"wifiClient": _format_network(wifi_client)}

    def GenerateVideo(self) -> Reply:
        with _errors_of_interface():
            return {"path": str(self.controller.generate_video())}

    def GetStatus(self) -> Reply:
        status = self.controller.get_status()
        return {
            "now": format_date(status.now),
            "batteryPercentage": status.battery_percentage,
            "freeSpaceInBytes": status.free_space,
            "wifiClient": {"state": status.wifi_client.state, "address": status.wifi_client.address},
        }

    def GetCameraStatus(self) -> Reply:
        with _errors_of_interface("CameraFailed"):
            return {"isConnected": self.controller.is_camera_connected()}

    def PowerOff(self) -> Reply:
        with _errors_of_interface("PowerOffFailed"):
            self.controller.power_off()
        return {}


@contextmanager
def _errors_of_interface(name_of_service_failure: str = "") -> Generator[None]:
    try:
        yield
    except DiskFullError as error:
        raise ServiceError(SERVICE_NAME, "DiskFull") from error
    except NoPictureError as error:
        raise ServiceError(SERVICE_NAME, "NoPicture") from error
    except InvalidNameError as error:
        raise ServiceError(SERVICE_NAME, "InvalidName") from error
    except InvalidPasswordError as error:
        raise ServiceError(SERVICE_NAME, "InvalidPassword") from error
    except InvalidTimeLapseError as error:
        raise ServiceError(SERVICE_NAME, "InvalidTimeLapse", reason=str(error)) from error
    except VideoFailedError as error:
        raise ServiceError(SERVICE_NAME, "VideoFailed", reason=str(error)) from error
    except ServiceFailedError as error:
        raise ServiceError(SERVICE_NAME, name_of_service_failure, reason=str(error)) from error


def _parse_interval(minutes: int) -> timedelta:
    try:
        return timedelta(minutes=minutes)
    except OverflowError as error:
        raise InvalidTimeLapseError("The interval is too long") from error


def _parse_first_picture_at(text: str | None) -> datetime | None:
    try:
        return parse_date(text) if text else None
    except ValueError as error:
        raise InvalidTimeLapseError(str(error)) from error


def _format_picture(picture: Picture) -> Reply:
    return {
        "id": picture.id,
        "takenAt": format_date(picture.taken_at),
        "intent": picture.intent.value,
        "path": str(picture.file_path),
        "thumbnailPath": str(picture.thumbnail_file_path),
    }


def _format_network(network: NetworkSettings) -> Reply:
    return {"enabled": network.enabled, "name": network.name, "hasPassword": network.password != ""}


def _format_device(device: Device) -> Reply:
    return {"macAddress": device.mac_address, "address": device.address, "name": device.name}


def _format_time_lapse(time_lapse: TimeLapse) -> Reply:
    next_picture_at = time_lapse.next_picture_at
    return {
        "enabled": time_lapse.enabled,
        "intervalInMinutes": time_lapse.interval // timedelta(minutes=1),
        "nextPictureAt": format_date(next_picture_at) if next_picture_at else None,
    }
