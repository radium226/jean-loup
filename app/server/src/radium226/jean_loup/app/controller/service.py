import pwd
import socket
import struct
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timedelta

from radium226.jean_loup.app.common.dates import format_date, parse_date
from radium226.jean_loup.app.common.varlink import ServiceError
from radium226.jean_loup.app.common.wifi_card import InvalidNameError, InvalidPasswordError
from radium226.jean_loup.app.controller.clients import Device, ServiceFailedError
from radium226.jean_loup.app.controller.controller import (
    Controller,
    FirmwareUpdateRefusedError,
    InvalidTimeLapseError,
    NoPictureError,
    has_update,
)
from radium226.jean_loup.app.controller.events import Event, Source
from radium226.jean_loup.app.controller.pictures import DiskFullError, Picture
from radium226.jean_loup.app.controller.schedule import TimeLapse
from radium226.jean_loup.app.controller.settings import NetworkSettings
from radium226.jean_loup.app.controller.video import VideoFailedError

SERVICE_NAME = "Controller"

WEBSITE_USER_NAME = "jean-loup-website"  # Only the website has its own user

# The ones of the interface. The others are only for the controller
EVENT_DETAIL_NAMES = {"source", "pictureId", "reason", "intervalInMinutes", "enabled", "name", "address"}

type Reply = dict[str, object]


class ControllerService:
    """Gives the controller its varlink interface."""

    def __init__(self, controller: Controller) -> None:
        self.controller = controller

    # varlink gives the socket of the caller when there is a parameter named _request
    def TakePicture(self, _request: socket.socket) -> Reply:
        with _errors_of_interface("CameraFailed"):
            return {"picture": _format_picture(self.controller.take_picture(source=find_source(_request)))}

    def ListPictures(self) -> Reply:
        return {"pictures": [_format_picture(picture) for picture in self.controller.pictures.list_all()]}

    def GetTimeLapse(self) -> Reply:
        return {"timeLapse": _format_time_lapse(self.controller.settings.time_lapse)}

    def SetTimeLapse(
        self,
        enabled: bool,  # noqa: FBT001
        intervalInMinutes: int,
        firstPictureAt: str | None,
        _request: socket.socket,
    ) -> Reply:
        with _errors_of_interface():
            time_lapse = self.controller.set_time_lapse(
                enabled=enabled,
                interval=_parse_interval(intervalInMinutes),
                first_picture_at=_parse_first_picture_at(firstPictureAt),
                source=find_source(_request),
            )
        return {"timeLapse": _format_time_lapse(time_lapse)}

    def GetWifiHotspot(self) -> Reply:
        return {"wifiHotspot": _format_network(self.controller.settings.wifi_hotspot)}

    def SetWifiHotspot(
        self,
        enabled: bool,  # noqa: FBT001
        name: str,
        password: str | None,
        _request: socket.socket,
    ) -> Reply:
        with _errors_of_interface():
            wifi_hotspot = self.controller.set_wifi_hotspot(
                enabled=enabled, name=name, password=password, source=find_source(_request)
            )
        return {"wifiHotspot": _format_network(wifi_hotspot)}

    def ListWifiHotspotDevices(self) -> Reply:
        with _errors_of_interface("WifiHotspotFailed"):
            devices = self.controller.list_wifi_hotspot_devices()
        return {"devices": [_format_device(device) for device in devices]}

    def GetWifiClient(self) -> Reply:
        return {"wifiClient": _format_network(self.controller.settings.wifi_client)}

    def SetWifiClient(
        self,
        enabled: bool,  # noqa: FBT001
        name: str,
        password: str | None,
        _request: socket.socket,
    ) -> Reply:
        with _errors_of_interface():
            wifi_client = self.controller.set_wifi_client(
                enabled=enabled, name=name, password=password, source=find_source(_request)
            )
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

    def PowerOff(self, _request: socket.socket) -> Reply:
        with _errors_of_interface("PowerOffFailed"):
            self.controller.power_off(find_source(_request))
        return {}

    def NotifySshSession(self, user: str, address: str, isConnected: bool) -> Reply:  # noqa: FBT001
        self.controller.handle_ssh_session(user=user, address=address, is_connected=isConnected)
        return {}

    def GetPisugarFirmware(self) -> Reply:
        with _errors_of_interface("PisugarFailed"):
            firmware = self.controller.get_firmware()
        return {
            "installedVersion": firmware.installed_version,
            "availableVersion": firmware.available_version,
            "hasUpdate": not self.controller.is_updating_firmware and has_update(firmware),
            "isUpdating": self.controller.is_updating_firmware,
            "updateProgress": firmware.update_progress,
            "failure": self.controller.firmware_failure,
        }

    def UpdatePisugarFirmware(self, _request: socket.socket) -> Reply:
        with _errors_of_interface("PisugarFailed"):
            self.controller.update_firmware(find_source(_request))
        return {}

    def ListEvents(self, limit: int, before: int | None) -> Reply:
        return {"events": [_format_event(event) for event in self.controller.events.list_latest(limit, before)]}


def find_source(client: socket.socket) -> Source:
    """Return who calls the controller, according to the user of the other program: the kernel gives it."""
    _, user_id, _ = struct.unpack("3i", client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
    try:
        is_website = pwd.getpwuid(user_id).pw_name == WEBSITE_USER_NAME
    except KeyError:
        is_website = False
    return Source.WEBSITE if is_website else Source.COMMAND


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
    except FirmwareUpdateRefusedError as error:
        raise ServiceError(SERVICE_NAME, "FirmwareUpdateRefused", reason=str(error)) from error
    except InvalidTimeLapseError as error:
        raise ServiceError(SERVICE_NAME, "InvalidTimeLapse", reason=str(error)) from error
    except VideoFailedError as error:
        raise ServiceError(SERVICE_NAME, "VideoFailed", reason=str(error)) from error
    except ServiceFailedError as error:
        raise ServiceError(SERVICE_NAME, name_of_service_failure, reason=str(error)) from error


def _format_event(event: Event) -> Reply:
    details = {name: value for name, value in event.details.items() if name in EVENT_DETAIL_NAMES}
    return {"id": event.id, "happenedAt": format_date(event.happened_at), "kind": event.kind, **details}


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
