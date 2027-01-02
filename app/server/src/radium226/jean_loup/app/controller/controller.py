"""What the machine does, and when. It's the only place which knows all the other services."""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event, Lock, RLock, Thread

from radium226.jean_loup.app.common.dates import format_date, now
from radium226.jean_loup.app.common.wifi_card import InvalidNameError, InvalidPasswordError, check_network
from radium226.jean_loup.app.controller.clients import (
    Camera,
    Device,
    Firmware,
    PiSugar,
    PiSugarStatus,
    ServiceFailedError,
    System,
    WifiClient,
    WifiClientStatus,
    WifiHotspot,
)
from radium226.jean_loup.app.controller.events import EventKind, Events, Source
from radium226.jean_loup.app.controller.networks import Networks
from radium226.jean_loup.app.controller.pictures import DiskFullError, Intent, Picture, Pictures
from radium226.jean_loup.app.controller.schedule import (
    LastRun,
    TimeLapse,
    first_date_after,
    last_alarm_before,
    was_started_by_alarm,
)
from radium226.jean_loup.app.controller.settings import NetworkSettings, Settings, SettingsStore
from radium226.jean_loup.app.controller.system_clock import SystemClock
from radium226.jean_loup.app.controller.video import Videos
from radium226.jean_loup.app.controller.visitors import Visitors

logger = logging.getLogger(__name__)

SHORTEST_INTERVAL = timedelta(minutes=1)
LONGEST_INTERVAL = timedelta(days=365)

LONGEST_SLEEP = 30  # In seconds: the clock can be changed in the meantime
CLOCK_PERIOD = timedelta(hours=1)
# In seconds. The PiSugar sometimes doesn't respond just after the start
PISUGAR_START_TIMEOUT = 15
PISUGAR_RETRY_DELAY = 1

# When the machine saves that it's on. Not more often, to spare the SD card
LAST_RUN_PERIOD = timedelta(minutes=5)

DEVICES_PERIOD = 10  # In seconds, to look for the ones which join or leave the hotspot

BUTTON_RETRY_DELAY = 30  # In seconds, when the PiSugar doesn't respond

# After an upgrade, the system is only confirmed once it's completely started. If the machine was powered off
# before, it would go back to the old one.
UPGRADE_CONFIRMATION_DELAY = 10  # In seconds


# To update the firmware of the PiSugar. It also needs the charger, as it must not stop in the middle
LOWEST_BATTERY_PERCENTAGE = 50


class InvalidTimeLapseError(Exception):
    pass


class FirmwareUpdateRefusedError(Exception):
    """Its text is one of the reasons of the interface."""


class NoPictureError(Exception):
    pass


@dataclass(frozen=True)
class Status:
    now: datetime
    battery_percentage: int | None
    free_space: int
    wifi_client: WifiClientStatus


@dataclass(frozen=True)
class Services:
    """What the controller uses, and what the tests replace."""

    camera: Camera
    pisugar: PiSugar
    wifi_hotspot: WifiHotspot
    wifi_client: WifiClient
    system: System
    clock: SystemClock


class Controller:
    def __init__(self, folder_path: Path, first_settings_file_path: Path, services: Services) -> None:
        self.first_settings_file_path = first_settings_file_path
        self.services = services
        self.pictures = Pictures(folder_path)
        self.videos = Videos(folder_path)
        self.visitors = Visitors()
        self.store = SettingsStore(folder_path)
        self.events = Events(folder_path)
        self.settings = Settings()
        self.networks = Networks(services.wifi_hotspot, services.wifi_client)

        self.settings_lock = RLock()
        self.camera_lock = Lock()
        self.video_lock = Lock()

        self.powers_off_by_itself = False
        self.clock_saved_at: datetime | None = None
        self.saved_alarm: datetime | None = None
        self.is_alarm_saved = False
        self.last_run_saved_at: datetime | None = None
        self.schedule_changed = Event()

        self.is_pisugar_failing = False
        self.is_upgrade_followed = False
        self.are_settings_imported = False
        self.power_lock = RLock()
        self.is_powering_off = False
        self.power_off_source: Source | None = None
        self.is_updating_firmware = False
        self.firmware_failure: str | None = None

    # At the start

    def start(self) -> None:
        """Do what depends on who started the machine, then run in the background."""
        self.settings = self._load_settings()
        self.powers_off_by_itself = self._read_pisugar()
        self._add_first_events()  # Now that the time is right, and before the last run is replaced
        self._save_last_run(started_by_alarm=self.powers_off_by_itself)
        self._plan_first_picture()
        if self.powers_off_by_itself:
            logger.info("The alarm has started the machine: it will power off")
        else:
            logger.info("Somebody has started the machine: it stays on")
            self.networks.change(self.settings.wifi_hotspot, self.settings.wifi_client)
            _run_in_background(self._follow_devices)
        _run_in_background(self._follow_schedule)
        _run_in_background(self._follow_button)

    def stop(self) -> None:
        """Say that the machine is powering off, if it is: the service can also be restarted alone."""
        if not self.is_powering_off:
            try:
                self.is_powering_off = self.services.system.is_stopping()
            except ServiceFailedError as error:
                logger.warning("The state of the system is unknown: %s", error)
        if self.is_powering_off:
            self.events.add(EventKind.POWERED_OFF, source=self.power_off_source)

    def _add_first_events(self) -> None:
        boot_id = self.services.system.read_boot_id()
        try:
            last_events = self.events.list_last_boot()
        except OSError:
            last_events = []  # Already in the logs
        if any(event.details.get("bootId") == boot_id for event in last_events):
            return  # Only the service has been restarted
        if last_events and all(event.kind is not EventKind.POWERED_OFF for event in last_events):
            last_run = self.store.load_last_run()
            last_dates = [last_events[-1].happened_at, *([last_run.on_at] if last_run else [])]
            self.events.add(EventKind.STOPPED_UNEXPECTEDLY, min(max(last_dates), now()))
        source = Source.ALARM if self.powers_off_by_itself else Source.SOMEBODY
        self.events.add(EventKind.POWERED_ON, source=source, bootId=boot_id)
        if self.are_settings_imported:
            self.events.add(EventKind.SETTINGS_IMPORTED)
        if self.is_pisugar_failing:
            self.events.add(EventKind.PISUGAR_FAILED)

    def _load_settings(self) -> Settings:
        try:
            first_settings = self.store.read_first_settings(self.first_settings_file_path)
            if first_settings is not None:
                _check_time_lapse(first_settings.time_lapse.interval)
                _check_network(first_settings.wifi_hotspot)
                _check_network(first_settings.wifi_client)
                self.store.save(first_settings)
                self.store.mark_as_imported(self.first_settings_file_path)
                self.are_settings_imported = True
                logger.info("The settings of the settings partition are imported")
        except (
            OSError,
            ValueError,
            TypeError,
            AttributeError,
            InvalidTimeLapseError,
            InvalidNameError,
            InvalidPasswordError,
        ):
            logger.exception("The settings of the settings partition are ignored")
        return self.store.load()

    def _plan_first_picture(self) -> None:
        time_lapse = self.settings.time_lapse
        if time_lapse.enabled and time_lapse.next_picture_at is None:
            self._change_time_lapse(time_lapse.after_picture(now()))

    def _read_pisugar(self) -> bool:
        """Take the time of the PiSugar, and return whether its alarm has started the machine."""
        try:
            status = self._wait_for_pisugar()
        except ServiceFailedError as error:
            # Nothing could start the machine again, so it has to stay on
            logger.warning("The PiSugar doesn't respond: %s", error)
            self.is_pisugar_failing = True
            return False
        # Without any network, the clock of the machine starts in the past. An empty PiSugar is even more late.
        if not self.services.clock.is_synchronized() and status.now > now():
            logger.info("The time is the one of the PiSugar: %s", format_date(status.now))
            self.services.clock.set(status.now)
        return was_started_by_alarm(now(), status.alarm_time, self.store.load_last_run())

    def _wait_for_pisugar(self) -> PiSugarStatus:
        end = time.monotonic() + PISUGAR_START_TIMEOUT
        while True:
            try:
                return self.services.pisugar.get_status()
            except ServiceFailedError as error:
                if time.monotonic() >= end:
                    raise
                logger.info("The PiSugar doesn't respond yet: %s", error)
            time.sleep(PISUGAR_RETRY_DELAY)

    # In the background

    def _follow_schedule(self) -> None:
        while True:
            self.schedule_changed.clear()
            try:
                self.do_what_is_due()
            except Exception:
                logger.exception("The schedule has failed")
            self.schedule_changed.wait(self._sleep_duration())

    def do_what_is_due(self) -> None:
        if self.is_updating_firmware:
            return  # A picture which is missed will be taken just after
        self._save_clock()
        self._follow_last_run()
        self._follow_upgrade()
        with self.settings_lock:
            time_lapse = self.settings.time_lapse
            is_picture_due = time_lapse.is_picture_due(now())
            if is_picture_due:
                # Before the picture: if something fails, the next one still has its date
                self._change_time_lapse(time_lapse.after_picture(now()))
            is_alarm_set = self._set_alarm()

        if is_picture_due:
            try:
                self.take_picture(Intent.TIME_LAPSE, Source.TIME_LAPSE)
            except Exception:
                # The machine still has to power off, otherwise its battery would soon be empty
                logger.exception("The picture has failed")

        # Without any alarm, nothing would start the machine again
        if self.powers_off_by_itself and is_alarm_set and self.settings.time_lapse.can_power_off(now()):
            self._power_off_after_boot()

    def _sleep_duration(self) -> float:
        next_picture_at = self.settings.time_lapse.next_picture_at
        if not self.settings.time_lapse.enabled or next_picture_at is None:
            return LONGEST_SLEEP
        return min(max((next_picture_at - now()).total_seconds(), 1), LONGEST_SLEEP)

    def _power_off_after_boot(self) -> None:
        try:
            if self.services.system.is_booting():
                return  # The next time
            if self.schedule_changed.wait(UPGRADE_CONFIRMATION_DELAY):
                return
            self._power_off(Source.TIME_LAPSE)
        except ServiceFailedError as error:
            logger.warning("The machine can't be powered off: %s", error)

    def _power_off(self, source: Source) -> None:
        with self.power_lock:
            if self.is_updating_firmware:
                raise ServiceFailedError("UpdatingFirmware", "The firmware of the PiSugar is being updated")
            self.is_powering_off, self.power_off_source = True, source  # The call doesn't always end
        self._save_last_run(started_by_alarm=False)
        try:
            self.services.system.power_off()
        except ServiceFailedError:
            self.is_powering_off, self.power_off_source = False, None
            raise

    def _follow_upgrade(self) -> None:
        """Find out how the last upgrade has ended, as neither of its scripts can know it."""
        if self.is_upgrade_followed:
            return
        try:
            system = self.services.system
            upgrade = system.read_last_upgrade()
            if upgrade is None or upgrade.revision == self.store.load_last_upgrade():
                self.is_upgrade_followed = True
                return
            if upgrade.boot_id == system.read_boot_id():
                return  # It hasn't rebooted yet
            is_cancelled = system.read_slot() != upgrade.slot
            if not is_cancelled and not system.is_running():
                return  # Not confirmed yet, so it can still go back to the other slot
            # Before the event: otherwise, it could be added at each boot
            self.store.save_last_upgrade(upgrade.revision)
            self.is_upgrade_followed = True
            self.events.add(EventKind.UPGRADE_CANCELLED if is_cancelled else EventKind.SYSTEM_UPGRADED)
        except (OSError, ServiceFailedError) as error:
            logger.warning("The end of the upgrade is unknown: %s", error)

    def _follow_pisugar(self, *, is_failing: bool) -> None:
        """Only keep the first failure, as the PiSugar is called again and again."""
        if is_failing and not self.is_pisugar_failing:
            self.events.add(EventKind.PISUGAR_FAILED)
        self.is_pisugar_failing = is_failing

    def _follow_last_run(self) -> None:
        """Save from time to time that the machine is on, and as soon as its alarm rings for nothing."""
        saved_at, next_picture_at = self.last_run_saved_at, self.settings.time_lapse.next_picture_at
        is_saved = saved_at is not None and timedelta(0) <= now() - saved_at < LAST_RUN_PERIOD
        if is_saved and next_picture_at is not None:
            is_saved = saved_at >= last_alarm_before(now(), next_picture_at.time())
        if not is_saved:
            self._save_last_run(started_by_alarm=self.powers_off_by_itself)

    def _save_last_run(self, *, started_by_alarm: bool) -> None:
        on_at = now()
        try:
            self.store.save_last_run(LastRun(on_at, started_by_alarm))
        except OSError as error:
            logger.warning("The last run can't be saved: %s", error)
        else:
            self.last_run_saved_at = on_at

    def _save_clock(self) -> None:
        """Give the time of the network to the PiSugar, which then has it when there is no network."""
        if self.clock_saved_at is not None and now() - self.clock_saved_at < CLOCK_PERIOD:
            return
        if self.services.clock.is_synchronized():
            try:
                self.services.pisugar.set_clock(now())
            except ServiceFailedError as error:
                logger.warning("The PiSugar doesn't have the right time: %s", error)
                self._follow_pisugar(is_failing=True)
            else:
                self.clock_saved_at = now()
                self._follow_pisugar(is_failing=False)

    def _set_alarm(self) -> bool:
        """Return whether the PiSugar will start the machine for the next picture."""
        time_lapse = self.settings.time_lapse
        alarm = time_lapse.next_picture_at if time_lapse.enabled else None
        if not self.is_alarm_saved or alarm != self.saved_alarm:
            try:
                self.services.pisugar.set_alarm(alarm)
            except ServiceFailedError as error:
                logger.warning("The alarm can't be set: %s", error)
                self.is_alarm_saved = False
                self._follow_pisugar(is_failing=True)
            else:
                self.saved_alarm = alarm
                self.is_alarm_saved = True
                self._follow_pisugar(is_failing=False)
        return self.is_alarm_saved

    def _follow_devices(self) -> None:
        while True:
            try:
                self.look_for_devices()
            except ServiceFailedError as error:
                logger.debug("The devices are unknown: %s", error)
            except Exception:
                logger.exception("The devices can't be followed")
            time.sleep(DEVICES_PERIOD)

    def look_for_devices(self) -> None:
        for move in self.visitors.update(self.list_wifi_hotspot_devices(), now()):
            self.events.add(
                EventKind.DEVICE_CONNECTED if move.is_connected else EventKind.DEVICE_DISCONNECTED,
                move.happened_at,
                name=move.device.name or move.device.mac_address,
                address=move.device.address,
            )

    def _follow_button(self) -> None:
        # The PiSugar remembers the gesture which has turned the machine on. But once the button is followed, a gesture
        # made while the PiSugar doesn't respond still counts
        are_first_gestures_forgotten = False
        while True:
            try:
                if not are_first_gestures_forgotten:
                    self.services.pisugar.forget_gestures()
                    are_first_gestures_forgotten = True
                for gesture in self.services.pisugar.watch_button():
                    self.handle_gesture(gesture)
            except ServiceFailedError as error:
                logger.debug("The button can't be used: %s", error)
            Event().wait(BUTTON_RETRY_DELAY)

    def handle_gesture(self, gesture: str) -> None:
        logger.info("The button has been used: %s", gesture)
        interval = self.settings.time_lapse.interval
        try:
            match gesture:
                case "single_tap":
                    self._show_signal("seen")
                    self.take_picture(Intent.AD_HOC, Source.BUTTON)
                    self._show_signal("done")
                case "double_tap":
                    self.set_time_lapse(enabled=False, interval=interval, first_picture_at=None, source=Source.BUTTON)
                    self._show_signal("stopped")
                case "long_tap":
                    self.set_time_lapse(
                        enabled=True, interval=interval, first_picture_at=now() + interval, source=Source.BUTTON
                    )
                    self._show_signal("started")
                case "power_off":
                    self._show_signal("powering_off")
                    self.power_off(Source.BUTTON)
        except ServiceFailedError, DiskFullError:
            logger.exception("The gesture has failed")
            self._show_signal("failed")

    def _show_signal(self, signal: str) -> None:
        """Confirm on the LEDs what has been done with a button."""
        try:
            self.services.pisugar.show_signal(signal)
        except ServiceFailedError as error:
            logger.warning("The LEDs can't be used: %s", error)

    # What the website and the command ask for

    def take_picture(self, intent: Intent = Intent.AD_HOC, source: Source | None = None) -> Picture:
        try:
            with self.camera_lock:
                self.pictures.check_free_space()
                taken_at = now()
                picture = self.pictures.add(self.services.camera.take_picture(), taken_at, intent)
        except Exception as error:
            self.events.add(EventKind.PICTURE_FAILED, source=source, reason=_describe_picture_failure(error))
            raise
        logger.info("A picture has been taken: %s", picture.id)
        self.events.add(EventKind.PICTURE_TAKEN, source=source, pictureId=picture.id)
        return picture

    def is_camera_connected(self) -> bool:
        return self.services.camera.is_connected()

    def generate_video(self) -> Path:
        with self.video_lock:
            pictures = [picture for picture in self.pictures.list_all() if picture.intent is Intent.TIME_LAPSE]
            if not pictures:
                raise NoPictureError
            self.pictures.check_free_space()
            is_new = not self.videos.is_up_to_date(pictures)
            file_path = self.videos.generate(pictures)
        if is_new:
            self.events.add(EventKind.VIDEO_MADE)
        return file_path

    def set_time_lapse(
        self, *, enabled: bool, interval: timedelta, first_picture_at: datetime | None, source: Source | None = None
    ) -> TimeLapse:
        _check_time_lapse(interval)
        with self.settings_lock:
            was_enabled = self.settings.time_lapse.enabled
            next_picture_at = None
            if enabled:
                next_picture_at = first_date_after(now(), first_picture_at or now(), interval)
            self._change_time_lapse(TimeLapse(enabled, interval, next_picture_at))
            if enabled:
                kind = EventKind.TIME_LAPSE_CHANGED if was_enabled else EventKind.TIME_LAPSE_STARTED
                self.events.add(kind, source=source, intervalInMinutes=interval // timedelta(minutes=1))
            elif was_enabled:
                self.events.add(EventKind.TIME_LAPSE_STOPPED, source=source)
            self._set_alarm()
            self.schedule_changed.set()
            return self.settings.time_lapse

    def set_wifi_hotspot(
        self, *, enabled: bool, name: str, password: str | None, source: Source | None = None
    ) -> NetworkSettings:
        """Without any password, it doesn't change."""
        with self.settings_lock:
            if password is None:
                password = self.settings.wifi_hotspot.password
            self._change_networks(wifi_hotspot=NetworkSettings(enabled, name, password))
            # Never the password: the website shows the events, and has no login
            self.events.add(EventKind.WIFI_HOTSPOT_CHANGED, source=source, enabled=enabled, name=name)
            return self.settings.wifi_hotspot

    def list_wifi_hotspot_devices(self) -> list[Device]:
        # Its service is only started when it's needed
        return self.services.wifi_hotspot.list_devices() if self.settings.wifi_hotspot.enabled else []

    def handle_ssh_session(self, *, user: str, address: str, is_connected: bool) -> None:
        kind = EventKind.SSH_CONNECTED if is_connected else EventKind.SSH_DISCONNECTED
        self.events.add(kind, name=user, address=address)

    def set_wifi_client(
        self, *, enabled: bool, name: str, password: str | None, source: Source | None = None
    ) -> NetworkSettings:
        """Without any password, it doesn't change."""
        with self.settings_lock:
            if password is None:
                password = self.settings.wifi_client.password
            self._change_networks(wifi_client=NetworkSettings(enabled, name, password))
            self.events.add(EventKind.WIFI_CLIENT_CHANGED, source=source, enabled=enabled, name=name)
            return self.settings.wifi_client

    def get_status(self) -> Status:
        try:
            battery_percentage = self.services.pisugar.get_status().battery_percentage
        except ServiceFailedError:
            battery_percentage = None
        return Status(now(), battery_percentage, self.pictures.free_space, self.networks.wifi_client_status)

    def get_firmware(self) -> Firmware:
        return self.services.pisugar.get_firmware()

    def update_firmware(self, source: Source) -> None:
        """Start to replace the firmware of the PiSugar. It goes on in the background, even if the caller leaves."""
        with self.power_lock:
            if self.is_updating_firmware:
                raise FirmwareUpdateRefusedError("already_updating")
            if self.is_powering_off:
                raise FirmwareUpdateRefusedError("powering_off")
            self._check_firmware_update()
            self.is_updating_firmware, self.firmware_failure = True, None
        _run_in_background(lambda: self.install_firmware(source))

    def _check_firmware_update(self) -> None:
        firmware = self.get_firmware()
        if firmware.available_version is None:
            raise FirmwareUpdateRefusedError("not_available")
        # After an upgrade, the machine may still go back to the other slot by itself
        if self.services.system.is_booting():
            raise FirmwareUpdateRefusedError("booting")
        if firmware.installed_version is None:
            return  # The last update was interrupted. The PiSugar knows nothing else, and this is how to repair it
        if not has_update(firmware):
            raise FirmwareUpdateRefusedError("already_installed")
        if not firmware.is_plugged_in:
            raise FirmwareUpdateRefusedError("not_plugged_in")
        if self.services.pisugar.get_status().battery_percentage < LOWEST_BATTERY_PERCENTAGE:
            raise FirmwareUpdateRefusedError("battery_too_low")

    def install_firmware(self, source: Source) -> None:
        logger.info("The firmware of the PiSugar is being updated")
        try:
            self.services.pisugar.update_firmware()
        except ServiceFailedError as error:
            logger.exception("The firmware of the PiSugar has not been updated")
            self.firmware_failure = str(error)
            self.events.add(EventKind.FIRMWARE_FAILED, source=source)
        else:
            logger.info("The firmware of the PiSugar has been updated")
            self.events.add(EventKind.FIRMWARE_UPDATED, source=source)
        # It has restarted, so it may have forgotten them. What handles its buttons also starts again by itself
        self.is_alarm_saved = False
        try:
            self.services.pisugar.set_clock(now())
        except ServiceFailedError as error:
            logger.warning("The PiSugar doesn't have the right time: %s", error)
        with self.settings_lock:
            self._set_alarm()
        self.is_updating_firmware = False
        self.schedule_changed.set()

    def power_off(self, source: Source) -> None:
        self._set_alarm()
        self._power_off(source)

    def _change_time_lapse(self, time_lapse: TimeLapse) -> None:
        self.settings = replace(self.settings, time_lapse=time_lapse)
        self.store.save(self.settings)

    def _change_networks(self, **networks: NetworkSettings) -> None:
        for network in networks.values():
            _check_network(network)
        with self.settings_lock:
            self.settings = replace(self.settings, **networks)
            self.store.save(self.settings)
            self.networks.change(self.settings.wifi_hotspot, self.settings.wifi_client)


def _check_time_lapse(interval: timedelta) -> None:
    if not SHORTEST_INTERVAL <= interval <= LONGEST_INTERVAL:
        raise InvalidTimeLapseError("The interval must be between 1 minute and 1 year")


def has_update(firmware: Firmware) -> bool:
    """Return whether the available firmware is newer, or repairs an update which was interrupted."""
    if firmware.available_version is None:
        return False
    if firmware.installed_version is None:
        return True
    return _parse_version(firmware.available_version) > _parse_version(firmware.installed_version)


def _parse_version(version: str) -> tuple[int, ...]:
    return tuple(int(number) for number in version.split("."))


def _describe_picture_failure(error: Exception) -> str:
    match error:
        case DiskFullError():
            return "disk_full"
        case ServiceFailedError(name="NoCamera"):
            return "no_camera"
        case _:
            return "camera_failed"


def _check_network(network: NetworkSettings) -> None:
    if network.enabled:
        check_network(network.name, network.password)


def _run_in_background(function: Callable[[], None]) -> None:
    Thread(target=function, daemon=True).start()
