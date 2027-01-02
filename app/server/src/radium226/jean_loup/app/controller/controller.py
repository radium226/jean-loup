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
    PiSugar,
    PiSugarStatus,
    ServiceFailedError,
    System,
    WifiClient,
    WifiClientStatus,
    WifiHotspot,
)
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

BUTTON_RETRY_DELAY = 30  # In seconds, when the PiSugar doesn't respond

# After an upgrade, the system is only confirmed once it's completely started. If the machine was powered off
# before, it would go back to the old one.
UPGRADE_CONFIRMATION_DELAY = 10  # In seconds


class InvalidTimeLapseError(Exception):
    pass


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
        self.store = SettingsStore(folder_path)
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

    # At the start

    def start(self) -> None:
        """Do what depends on who started the machine, then run in the background."""
        self.settings = self._load_settings()
        self.powers_off_by_itself = self._read_pisugar()
        self._save_last_run(started_by_alarm=self.powers_off_by_itself)
        self._plan_first_picture()
        if self.powers_off_by_itself:
            logger.info("The alarm has started the machine: it will power off")
        else:
            logger.info("Somebody has started the machine: it stays on")
            self.networks.change(self.settings.wifi_hotspot, self.settings.wifi_client)
        _run_in_background(self._follow_schedule)
        _run_in_background(self._follow_button)

    def _load_settings(self) -> Settings:
        try:
            first_settings = self.store.read_first_settings(self.first_settings_file_path)
            if first_settings is not None:
                _check_time_lapse(first_settings.time_lapse.interval)
                _check_network(first_settings.wifi_hotspot)
                _check_network(first_settings.wifi_client)
                self.store.save(first_settings)
                self.store.mark_as_imported(self.first_settings_file_path)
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
        self._save_clock()
        self._follow_last_run()
        with self.settings_lock:
            time_lapse = self.settings.time_lapse
            is_picture_due = time_lapse.is_picture_due(now())
            if is_picture_due:
                # Before the picture: if something fails, the next one still has its date
                self._change_time_lapse(time_lapse.after_picture(now()))
            is_alarm_set = self._set_alarm()

        if is_picture_due:
            try:
                self.take_picture(Intent.TIME_LAPSE)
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
            self._save_last_run(started_by_alarm=False)
            self.services.system.power_off()
        except ServiceFailedError as error:
            logger.warning("The machine can't be powered off: %s", error)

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
            else:
                self.clock_saved_at = now()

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
            else:
                self.saved_alarm = alarm
                self.is_alarm_saved = True
        return self.is_alarm_saved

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
                    self.take_picture(Intent.AD_HOC)
                    self._show_signal("done")
                case "double_tap":
                    self.set_time_lapse(enabled=False, interval=interval, first_picture_at=None)
                    self._show_signal("stopped")
                case "long_tap":
                    self.set_time_lapse(enabled=True, interval=interval, first_picture_at=now() + interval)
                    self._show_signal("started")
                case "power_off":
                    self._show_signal("powering_off")
                    self.power_off()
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

    def take_picture(self, intent: Intent = Intent.AD_HOC) -> Picture:
        with self.camera_lock:
            self.pictures.check_free_space()
            taken_at = now()
            picture = self.pictures.add(self.services.camera.take_picture(), taken_at, intent)
        logger.info("A picture has been taken: %s", picture.id)
        return picture

    def is_camera_connected(self) -> bool:
        return self.services.camera.is_connected()

    def generate_video(self) -> Path:
        with self.video_lock:
            pictures = [picture for picture in self.pictures.list_all() if picture.intent is Intent.TIME_LAPSE]
            if not pictures:
                raise NoPictureError
            self.pictures.check_free_space()
            return self.videos.generate(pictures)

    def set_time_lapse(self, *, enabled: bool, interval: timedelta, first_picture_at: datetime | None) -> TimeLapse:
        _check_time_lapse(interval)
        with self.settings_lock:
            next_picture_at = None
            if enabled:
                next_picture_at = first_date_after(now(), first_picture_at or now(), interval)
            self._change_time_lapse(TimeLapse(enabled, interval, next_picture_at))
            self._set_alarm()
            self.schedule_changed.set()
            return self.settings.time_lapse

    def set_wifi_hotspot(self, *, enabled: bool, name: str, password: str | None) -> NetworkSettings:
        """Without any password, it doesn't change."""
        with self.settings_lock:
            if password is None:
                password = self.settings.wifi_hotspot.password
            self._change_networks(wifi_hotspot=NetworkSettings(enabled, name, password))
            return self.settings.wifi_hotspot

    def list_wifi_hotspot_devices(self) -> list[Device]:
        # Its service is only started when it's needed
        return self.services.wifi_hotspot.list_devices() if self.settings.wifi_hotspot.enabled else []

    def set_wifi_client(self, *, enabled: bool, name: str, password: str | None) -> NetworkSettings:
        """Without any password, it doesn't change."""
        with self.settings_lock:
            if password is None:
                password = self.settings.wifi_client.password
            self._change_networks(wifi_client=NetworkSettings(enabled, name, password))
            return self.settings.wifi_client

    def get_status(self) -> Status:
        try:
            battery_percentage = self.services.pisugar.get_status().battery_percentage
        except ServiceFailedError:
            battery_percentage = None
        return Status(now(), battery_percentage, self.pictures.free_space, self.networks.wifi_client_status)

    def power_off(self) -> None:
        self._set_alarm()
        self._save_last_run(started_by_alarm=False)
        self.services.system.power_off()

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


def _check_network(network: NetworkSettings) -> None:
    if network.enabled:
        check_network(network.name, network.password)


def _run_in_background(function: Callable[[], None]) -> None:
    Thread(target=function, daemon=True).start()
