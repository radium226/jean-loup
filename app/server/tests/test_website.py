import http.client
import json
import os
import socket
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from pathlib import Path

import pytest
from click.testing import CliRunner
from conftest import FAKE_SERVICES, StartService, wait_until
from fakes.pisugar import create_fake_pisugar
from fakes.wifi_hotspot import DEVICES
from starlette.testclient import TestClient

from radium226.jean_loup.app.command import cli
from radium226.jean_loup.app.common.dates import format_date
from radium226.jean_loup.app.common.systemd import notify_ready
from radium226.jean_loup.app.website.logs import parse_line
from radium226.jean_loup.app.website.server import create_app, open_port

JSON = {"Content-Type": "application/json"}
FAKE_PROGRAMS_FOLDER_PATH = Path(__file__).parent / "fakes/bin"


class Website:
    def __init__(self, port: int) -> None:
        self.port = port

    def request(self, method: str, path: str, content: object = None, **headers: str) -> tuple[int, bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        body = None if method == "GET" else json.dumps({} if content is None else content)
        connection.request(method, path, body, {**(JSON if body else {}), **headers})
        response = connection.getresponse()
        return response.status, response.read()

    def call(self, method: str, path: str, content: object = None) -> object:
        status, body = self.request(method, f"/api/{path}", content)
        assert status == HTTPStatus.OK, body
        return json.loads(body)

    def is_ready(self) -> bool:
        with socket.socket() as client:
            return client.connect_ex(("127.0.0.1", self.port)) == 0


@pytest.fixture
def website(tmp_path: Path, start_service: StartService, monkeypatch: pytest.MonkeyPatch) -> Website:
    create_fake_pisugar(tmp_path)
    (tmp_path / "firmware").mkdir()
    (tmp_path / "firmware/version").write_text("1.4.5")
    monkeypatch.setenv("JEAN_LOUP_FIRMWARE_FOLDER", str(tmp_path / "firmware"))
    monkeypatch.setenv("JEAN_LOUP_FAKE_PISUGAR", str(tmp_path / "registers.json"))
    monkeypatch.setenv("PATH", f"{FAKE_PROGRAMS_FOLDER_PATH}:{os.environ['PATH']}")
    for name, command in FAKE_SERVICES.items():
        start_service(name, *command, tmp_path)
    start_service("Controller", "jean-loup-controller", JEAN_LOUP_DATA_FOLDER=tmp_path)
    with socket.socket() as free_socket:
        free_socket.bind(("127.0.0.1", 0))
        port = free_socket.getsockname()[1]
    start_service(
        "Controller",  # The website has no socket of its own
        "jean-loup-website",
        JEAN_LOUP_DATA_FOLDER=tmp_path,
        JEAN_LOUP_WEBSITE_HOSTS="127.0.0.1 127.0.0.2",
        JEAN_LOUP_WEBSITE_PORT=str(port),
    )
    website = Website(port)
    wait_until(website.is_ready)
    return website


def test_systemd_knows_when_the_website_is_ready(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as systemd:
        monkeypatch.chdir(tmp_path)  # The path of a socket can't be long
        systemd.bind("notify")
        monkeypatch.setenv("NOTIFY_SOCKET", "notify")
        notify_ready()
        assert systemd.recv(100) == b"READY=1"


def test_pictures(website: Website) -> None:
    assert website.call("GET", "pictures") == []
    picture = website.call("POST", "pictures")
    assert isinstance(picture, dict)
    assert website.call("GET", "pictures") == [picture]
    for name in ("url", "thumbnailUrl"):
        status, content = website.request("GET", picture[name])
        assert status == HTTPStatus.OK
        assert content.startswith(b"\xff\xd8")  # JPEG


def test_camera_status(website: Website, tmp_path: Path) -> None:
    assert website.call("GET", "camera") == {"isConnected": True}
    (tmp_path / "unplugged").touch()
    assert website.call("GET", "camera") == {"isConnected": False}


def test_a_browser_can_read_a_part_of_a_file(website: Website) -> None:
    # Safari only plays the videos of the servers which allow it
    picture = website.call("POST", "pictures")
    assert isinstance(picture, dict)
    status, content = website.request("GET", picture["url"], Range="bytes=0-1")
    assert (status, content) == (HTTPStatus.PARTIAL_CONTENT, b"\xff\xd8")


def test_the_ui(website: Website) -> None:
    status, content = website.request("GET", "/")
    assert status == HTTPStatus.OK
    assert b"<title>Jean-Loup</title>" in content


def test_settings(website: Website) -> None:
    next_picture_at = format_date(datetime.now(UTC) + timedelta(hours=3))
    time_lapse = {"enabled": True, "intervalInMinutes": 1500, "firstPictureAt": next_picture_at}
    expected = {"enabled": True, "intervalInMinutes": 1500, "nextPictureAt": next_picture_at}
    assert website.call("PUT", "time-lapse", time_lapse) == expected
    assert website.call("GET", "time-lapse") == expected

    # The website has no login, so it never shows the passwords
    wifi_hotspot = {"enabled": True, "name": "Balcony"}
    expected = wifi_hotspot | {"hasPassword": True}
    assert website.call("PUT", "wifi-hotspot", wifi_hotspot | {"password": "tomatoes"}) == expected
    assert website.call("PUT", "wifi-hotspot", wifi_hotspot) == expected
    assert website.call("GET", "wifi-hotspot") == expected
    wait_until(lambda: website.call("GET", "wifi-hotspot/devices") == DEVICES)
    wifi_client = {"enabled": True, "name": "Home"}
    expected = wifi_client | {"hasPassword": True}
    assert website.call("PUT", "wifi-client", wifi_client | {"password": "cucumbers"}) == expected
    assert website.call("GET", "wifi-client") == expected
    status, body = website.request("PUT", "/api/wifi-hotspot", wifi_hotspot | {"password": "short"})
    assert (status, json.loads(body)["error"]) == (HTTPStatus.BAD_REQUEST, "InvalidPassword")


def test_logs(website: Website) -> None:
    logs = website.call("GET", "logs")
    assert isinstance(logs, list)
    assert [line["service"] for line in logs] == ["controller", "camera", "pisugar"]
    assert website.call("GET", "logs?service=camera") == [
        {
            "writtenAt": "2026-01-01T12:00:01Z",
            "service": "camera",
            "message": "Taking a picture",
            "isProblem": False,
        }
    ]
    # Only the ones of the application
    assert website.request("GET", "/api/logs?service=sshd")[0] == HTTPStatus.BAD_REQUEST


def test_events(website: Website) -> None:
    picture = website.call("POST", "pictures")
    assert isinstance(picture, dict)
    events = website.call("GET", "events")
    assert isinstance(events, list)
    assert [event["kind"] for event in events] == ["picture_taken", "powered_on"]
    assert events[0]["pictureId"] == picture["id"]
    assert set(events[1]) == {"id", "happenedAt", "kind", "source"}
    assert website.call("GET", f"events?before={events[0]['id']}") == events[1:]
    assert website.request("GET", "/api/events?before=yesterday")[0] == HTTPStatus.BAD_REQUEST


def test_the_firmware_of_the_pisugar_is_updated(website: Website, tmp_path: Path, start_service: StartService) -> None:
    def get_firmware() -> dict[str, object]:
        firmware = website.call("GET", "pisugar-firmware")
        assert isinstance(firmware, dict)
        return firmware

    def update() -> tuple[int, object]:
        status, body = website.request("POST", "/api/pisugar-firmware/update")
        return status, json.loads(body)

    idle = {"installedVersion": "1.3.4", "availableVersion": "1.4.5", "hasUpdate": True, "isUpdating": False}
    assert get_firmware() == idle
    systemd_folder_path = Path(os.environ["JEAN_LOUP_SYSTEMD_FOLDER"])
    start_service("PiSugar", "python", "-m", "fakes.systemd", systemd_folder_path)
    wait_until((systemd_folder_path / "io.systemd.Manager").exists)

    # It fails, and the website still says it later
    (tmp_path / "programmer").write_text("broken")
    assert update() == (HTTPStatus.OK, {})
    wait_until(lambda: not get_firmware()["isUpdating"])
    failure = get_firmware()
    assert failure.pop("failure") == "Refused: MCU reported a Flash write error"
    assert failure == idle

    # The progress is the same for everybody, and nobody can start it again
    (tmp_path / "programmer").write_text("slow")
    assert update() == (HTTPStatus.OK, {})
    wait_until(lambda: get_firmware().get("updateProgress") == 25)
    assert get_firmware()["hasUpdate"] is False
    assert update() == (HTTPStatus.CONFLICT, {"error": "FirmwareUpdateRefused", "reason": "already_updating"})
    (tmp_path / "programmer").unlink()
    wait_until(lambda: not get_firmware()["isUpdating"])
    assert get_firmware() == idle | {"installedVersion": "1.4.5", "hasUpdate": False}
    assert update() == (HTTPStatus.CONFLICT, {"error": "FirmwareUpdateRefused", "reason": "already_installed"})

    events = website.call("GET", "events")
    assert isinstance(events, list)
    assert [event["kind"] for event in events[:2]] == ["firmware_updated", "firmware_failed"]


def test_what_systemd_says_about_a_service_is_in_its_logs() -> None:
    entry = {
        "__REALTIME_TIMESTAMP": "1767268800000000",
        "_SYSTEMD_UNIT": "init.scope",
        "UNIT": "jean-loup-wifi-hotspot.service",
        "PRIORITY": "3",
        "MESSAGE": [*"Échec".encode()],
    }
    line = parse_line(json.dumps(entry).encode())
    assert (line["service"], line["message"], line["isProblem"]) == ("wifi-hotspot", "Échec", True)


def test_there_is_no_video_without_any_picture(website: Website) -> None:
    status, body = website.request("POST", "/api/video")
    assert (status, json.loads(body)["error"]) == (HTTPStatus.NOT_FOUND, "NoPicture")


def test_the_settings_are_not_public(website: Website) -> None:
    for path in ("/pictures/../settings.json", "/pictures/%2e%2e/settings.json", "/settings.json"):
        status, body = website.request("GET", path)
        assert status in {HTTPStatus.NOT_FOUND, HTTPStatus.FORBIDDEN}
        assert b"password" not in body


def test_another_website_cannot_use_the_machine(website: Website) -> None:
    status, _ = website.request("POST", "/api/pictures", **{"Content-Type": "text/plain"})
    assert status == HTTPStatus.UNSUPPORTED_MEDIA_TYPE
    assert website.call("GET", "pictures") == []


def test_invalid_requests(website: Website) -> None:
    for content in ([], {}, {"enabled": True}, {"enabled": True, "intervalInMinutes": 5, "unknown": 1}):
        assert website.request("PUT", "/api/time-lapse", content)[0] == HTTPStatus.BAD_REQUEST
    status, body = website.request("PUT", "/api/time-lapse", {"enabled": True, "intervalInMinutes": "five"})
    assert (status, json.loads(body)["error"]) == (HTTPStatus.BAD_REQUEST, "InvalidParameter")
    assert website.request("GET", "/api/unknown")[0] == HTTPStatus.NOT_FOUND
    assert website.request("DELETE", "/api/pictures")[0] == HTTPStatus.METHOD_NOT_ALLOWED


def test_the_controller_is_not_running(tmp_path: Path, sockets_folder: None) -> None:  # noqa: ARG001
    with TestClient(create_app(tmp_path)) as client:
        response = client.get("/api/status")
    assert (response.status_code, response.json()["error"]) == (HTTPStatus.SERVICE_UNAVAILABLE, "NotRunning")


def test_the_website_has_several_addresses(website: Website) -> None:
    for address in ("127.0.0.1", "127.0.0.2"):
        socket.create_connection((address, website.port), timeout=5).close()


def test_an_ipv6_address_also_accepts_ipv4() -> None:
    with open_port("::", 0) as server_socket:
        port = server_socket.getsockname()[1]
        socket.create_connection(("127.0.0.1", port), timeout=5).close()


def test_the_command(website: Website) -> None:
    def run(*args: str) -> str:
        result = CliRunner().invoke(cli, args)
        assert result.exit_code == 0, result.output
        return result.output

    assert run("camera-status").strip() == "Connected"
    path = run("take-picture").strip()
    assert run("list-pictures").strip() == path
    assert "every 90 minutes" in run("start-time-lapse", "--interval", "90")
    run("set-wifi-hotspot", "--name", "Balcony", "--password", "tomatoes")
    run("set-wifi-client", "--name", "Home", "--password", "cucumbers")
    wait_until(lambda: "Home (connected, 192.168.1.50)" in run("status"))
    status = run("status")
    assert "87 %" in status
    assert "Balcony" in status
    assert "10.42.0.101 Pixel-9" in run("list-wifi-hotspot-devices")
    assert "disabled" in run("stop-time-lapse")
    assert website.call("GET", "time-lapse") == {"enabled": False, "intervalInMinutes": 90}
    first_event, *_, last_event = run("list-events").splitlines()
    assert first_event.endswith("powered on (source: somebody)")
    assert last_event.endswith("time lapse stopped (source: command)")

    result = CliRunner().invoke(cli, ["set-wifi-hotspot", "--password", "short"])
    assert result.exit_code == 1
    assert "InvalidPassword" in result.output
