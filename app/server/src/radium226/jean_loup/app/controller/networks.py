"""Turns the Wi-Fi hotspot and the Wi-Fi client on and off.

They share a card, which can only use one channel at a time: the hotspot follows the one of the client.
"""

import logging
import time
from threading import Event, Lock, Thread

from radium226.jean_loup.app.controller.clients import ServiceFailedError, WifiClient, WifiClientStatus, WifiHotspot
from radium226.jean_loup.app.controller.settings import NetworkSettings

logger = logging.getLogger(__name__)

RETRY_DELAY = 30  # In seconds, when a service has failed
REPLY_DELAY = 2  # In seconds: the reply to who changes a network must first go through it


class Networks:
    def __init__(self, wifi_hotspot: WifiHotspot, wifi_client: WifiClient) -> None:
        self.wifi_hotspot = wifi_hotspot
        self.wifi_client = wifi_client
        self.wifi_client_status = WifiClientStatus()
        # The last one of the client. The hotspot keeps it, so that it only restarts when it has to
        self.channel: int | None = None

        # What is asked, then what is really done
        self.wifi_hotspot_settings = NetworkSettings()
        self.wifi_client_settings = NetworkSettings()
        self.applied_wifi_hotspot: tuple[NetworkSettings, int | None] | None = None
        self.applied_wifi_client: NetworkSettings | None = None

        self.start_lock = Lock()
        self.is_started = False
        self.has_changed = Event()
        self.can_watch_wifi_client = Event()

    def change(self, wifi_hotspot: NetworkSettings, wifi_client: NetworkSettings) -> None:
        """Change what is asked. It's done in the background, and done again until it works."""
        self.wifi_hotspot_settings = wifi_hotspot
        self.wifi_client_settings = wifi_client
        self.has_changed.set()
        with self.start_lock:
            if not self.is_started:
                self.is_started = True
                Thread(target=self._apply_changes, daemon=True).start()
                Thread(target=self._watch_wifi_client, daemon=True).start()

    def apply(self) -> bool:
        """Turn on and off what has changed, and return whether everything has worked."""
        # The client is first, because the hotspot depends on it. But the hotspot doesn't wait for the connection: it's
        # the only way to correct a wrong password
        is_wifi_client_applied = self._apply_wifi_client()
        return self._apply_wifi_hotspot() and is_wifi_client_applied

    def handle_wifi_client_status(self, status: WifiClientStatus) -> None:
        if status.state != self.wifi_client_status.state:
            logger.info("The Wi-Fi client is %s", status.state.replace("_", " "))
        self.wifi_client_status = status
        self.channel = status.channel or self.channel
        self.has_changed.set()

    def _apply_wifi_client(self) -> bool:
        wifi_client = self.wifi_client_settings
        if wifi_client == self.applied_wifi_client:
            return True
        try:
            if wifi_client.enabled:
                self.wifi_client.turn_on(wifi_client)
                self.can_watch_wifi_client.set()
            else:
                self.wifi_client.turn_off()
        except ServiceFailedError as error:
            logger.warning("The Wi-Fi client has failed: %s", error)
            return False
        self.applied_wifi_client = wifi_client
        return True

    def _apply_wifi_hotspot(self) -> bool:
        wifi_hotspot = self.wifi_hotspot_settings
        channel = self.channel if wifi_hotspot.enabled else None
        if (wifi_hotspot, channel) == self.applied_wifi_hotspot:
            return True
        try:
            if wifi_hotspot.enabled:
                self.wifi_hotspot.turn_on(wifi_hotspot, channel)
                logger.info("The Wi-Fi hotspot is on: %s", wifi_hotspot.name)
            else:
                self.wifi_hotspot.turn_off()
        except ServiceFailedError as error:
            logger.warning("The Wi-Fi hotspot has failed: %s", error)
            return False
        self.applied_wifi_hotspot = (wifi_hotspot, channel)
        return True

    def _apply_changes(self) -> None:
        while True:
            self.has_changed.clear()
            is_applied = self.apply()
            self.has_changed.wait(None if is_applied else RETRY_DELAY)
            time.sleep(REPLY_DELAY)

    def _watch_wifi_client(self) -> None:
        while True:
            self.can_watch_wifi_client.wait()
            try:
                for status in self.wifi_client.watch_status():
                    self.handle_wifi_client_status(status)
            except ServiceFailedError as error:
                logger.warning("The Wi-Fi client has stopped: %s", error)
            # The service has forgotten the network, so it has to be turned on again
            self.can_watch_wifi_client.clear()
            self.applied_wifi_client = None
            self.handle_wifi_client_status(WifiClientStatus())
