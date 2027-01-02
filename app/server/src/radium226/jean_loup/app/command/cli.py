import time
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import varlink
from click import ClickException, DateTime, IntRange, confirmation_option, echo, group, option, version_option

from radium226.jean_loup.app.common.dates import format_date, parse_date
from radium226.jean_loup.app.common.varlink import connect, error_reason

TIMEOUT = 100  # In seconds: a picture can be slow
VIDEO_TIMEOUT = 60 * 60

FIRMWARE_PERIOD = 1  # In seconds
FIRMWARE_REFUSALS = {
    "already_installed": "The PiSugar already has this firmware, or a newer one",
    "already_updating": "The firmware is already being updated",
    "battery_too_low": "The battery has to be at 50 % or more",
    "booting": "The machine is still starting: try again in a minute",
    "not_available": "There is no firmware on this machine: the pisugar-firmware package isn't installed",
    "not_plugged_in": "The charger has to be plugged in",
    "powering_off": "The machine is powering off",
}


@group()
@version_option(package_name="radium226-jean-loup")
def cli() -> None:
    """Take time-lapses of plants with a Raspberry Pi."""


@cli.command()
def status() -> None:
    """Show the battery, the free space and the next picture."""
    with _controller() as controller:
        machine = controller.GetStatus()
        time_lapse = controller.GetTimeLapse()["timeLapse"]
        wifi_hotspot = controller.GetWifiHotspot()["wifiHotspot"]
        wifi_client = controller.GetWifiClient()["wifiClient"]
    battery_percentage = machine.get("batteryPercentage")
    echo(f"Battery:       {'unknown' if battery_percentage is None else f'{battery_percentage} %'}")
    echo(f"Free space:    {machine['freeSpaceInBytes'] // 1024**2} MB")
    _show_time_lapse(time_lapse)
    echo(f"Wi-Fi hotspot: {wifi_hotspot['name'] if wifi_hotspot['enabled'] else 'disabled'}")
    echo(f"Wi-Fi client:  {_describe_wifi_client(wifi_client, machine['wifiClient'])}")


@cli.command()
def camera_status() -> None:
    """Show whether the camera is connected."""
    with _controller() as controller:
        is_connected = controller.GetCameraStatus()["isConnected"]
    echo("Connected" if is_connected else "Not connected")


@cli.command()
def take_picture() -> None:
    """Take a picture now, and show the path of its file."""
    with _controller() as controller:
        echo(controller.TakePicture()["picture"]["path"])


@cli.command()
def list_pictures() -> None:
    """Show the paths of the pictures, from the oldest to the latest."""
    with _controller() as controller:
        for picture in controller.ListPictures()["pictures"]:
            echo(picture["path"])


@cli.command()
def generate_video() -> None:
    """Make the video of the time-lapse, and show the path of its file."""
    with _controller(VIDEO_TIMEOUT) as controller:
        echo(controller.GenerateVideo()["path"])


@cli.command()
@option("--interval", type=IntRange(min=1), required=True, help="The number of minutes between two pictures.")
@option(
    "--first-picture-at",
    type=DateTime(["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]),
    help="In the time zone of the machine. By default, it's after one interval.",
)
def start_time_lapse(interval: int, first_picture_at: datetime | None) -> None:
    """Take a picture regularly."""
    with _controller() as controller:
        reply = controller.SetTimeLapse(
            True,  # noqa: FBT003
            interval,
            format_date(first_picture_at.astimezone()) if first_picture_at else None,
        )
    _show_time_lapse(reply["timeLapse"])


@cli.command()
def stop_time_lapse() -> None:
    """Don't take the next pictures. The other ones are kept."""
    with _controller() as controller:
        time_lapse = controller.GetTimeLapse()["timeLapse"]
        reply = controller.SetTimeLapse(False, time_lapse["intervalInMinutes"], None)  # noqa: FBT003
    _show_time_lapse(reply["timeLapse"])


@cli.command()
@option("--name", help="The name of the network.")
@option("--password", help="Between 8 and 63 characters. By default, it doesn't change.")
@option("--enabled/--disabled", default=True, show_default=True)
def set_wifi_hotspot(name: str | None, password: str | None, *, enabled: bool) -> None:
    """Create a Wi-Fi network, or stop it."""
    with _controller() as controller:
        wifi_hotspot = controller.GetWifiHotspot()["wifiHotspot"]
        controller.SetWifiHotspot(enabled, name or wifi_hotspot["name"], password)


@cli.command()
def list_wifi_hotspot_devices() -> None:
    """Show the devices which are connected to the hotspot."""
    with _controller() as controller:
        for device in controller.ListWifiHotspotDevices()["devices"]:
            echo(f"{device['macAddress']} {device.get('address', '(connecting)')} {device.get('name', '')}".strip())


@cli.command()
@option("--name", help="The name of the network.")
@option("--password", help="Between 8 and 63 characters. By default, it doesn't change.")
@option("--enabled/--disabled", default=True, show_default=True)
def set_wifi_client(name: str | None, password: str | None, *, enabled: bool) -> None:
    """Join a Wi-Fi network, or leave it."""
    with _controller() as controller:
        wifi_client = controller.GetWifiClient()["wifiClient"]
        controller.SetWifiClient(enabled, name or wifi_client["name"], password)


@cli.command()
def pisugar_firmware() -> None:
    """Show the version of the firmware of the PiSugar, and whether there is a newer one."""
    with _controller() as controller:
        firmware = controller.GetPisugarFirmware()
    _show_firmware(firmware)


@cli.command()
@confirmation_option(
    prompt="Keep the charger plugged in until the end: an interrupted update leaves the PiSugar without any firmware, "
    "and the old version can't be installed again. Nobody knows yet whether the PiSugar cuts the power of the machine "
    "when it restarts. Update?"
)
def update_pisugar_firmware() -> None:
    """Install the available firmware on the PiSugar."""
    with _controller() as controller:
        try:
            controller.UpdatePisugarFirmware()
        except varlink.VarlinkError as error:
            reason = FIRMWARE_REFUSALS.get(error_reason(error))
            if reason is None:
                raise
            raise ClickException(reason) from error
        echo("The update goes on even if this command is stopped. ")
        last_progress = None
        while (firmware := controller.GetPisugarFirmware())["isUpdating"]:
            progress = firmware.get("updateProgress")
            if progress is not None and progress != last_progress:
                echo(f"{progress} %")
                last_progress = progress
            time.sleep(FIRMWARE_PERIOD)
    if firmware.get("failure"):
        raise ClickException(f"The update has failed: {firmware['failure']}")
    _show_firmware(firmware)


@cli.command()
@option("--limit", type=IntRange(min=1), default=50, show_default=True, help="How many of them.")
def list_events(limit: int) -> None:
    """Show the last things which have happened, from the oldest to the latest."""
    with _controller() as controller:
        for event in reversed(controller.ListEvents(limit, None)["events"]):
            echo(_describe_event(event))


@cli.command()
@confirmation_option(prompt="Without any PiSugar, nothing starts the machine again. Power off?")
def power_off() -> None:
    """Power off the machine. The PiSugar starts it again for the next picture."""
    with _controller() as controller:
        controller.PowerOff()


def _describe_wifi_client(wifi_client: dict[str, Any], status: dict[str, Any]) -> str:
    if not wifi_client["enabled"]:
        return "disabled"
    address = f", {status['address']}" if status.get("address") else ""
    return f"{wifi_client['name']} ({status['state'].replace('_', ' ')}{address})"


def _show_firmware(firmware: dict[str, Any]) -> None:
    installed_version, available_version = firmware.get("installedVersion"), firmware.get("availableVersion")
    if firmware["isUpdating"]:
        echo("The firmware is being updated")
        return
    echo(f"Installed: {installed_version or 'none, because its update was interrupted'}")
    echo(f"Available: {available_version or 'none'}")
    if available_version not in {None, installed_version}:
        echo("To install it: jean-loup update-pisugar-firmware")


def _describe_event(event: dict[str, Any]) -> str:
    happened_at = parse_date(event.pop("happenedAt")).astimezone()
    del event["id"]
    kind = event.pop("kind").replace("_", " ")
    details = ", ".join(f"{name}: {value}" for name, value in event.items() if value is not None)
    return f"{happened_at:%Y-%m-%d %H:%M:%S}  {kind}{f' ({details})' if details else ''}"


def _show_time_lapse(time_lapse: dict[str, Any]) -> None:
    if not time_lapse["enabled"]:
        echo("Time-lapse:    disabled")
        return
    next_picture_at = parse_date(time_lapse["nextPictureAt"]).astimezone()
    echo(f"Time-lapse:    every {time_lapse['intervalInMinutes']} minutes")
    echo(f"Next picture:  {next_picture_at:%Y-%m-%d %H:%M}")


@contextmanager
def _controller(timeout: float = TIMEOUT) -> Generator[Any]:
    try:
        with connect("Controller", timeout) as controller:
            yield controller
    except varlink.VarlinkError as error:
        raise ClickException(error_reason(error)) from error
    except PermissionError as error:
        raise ClickException("Only root and the users of the jean-loup group can do this") from error
    except OSError as error:
        raise ClickException(f"The controller doesn't respond: {error}") from error
