import http.client
import json
import socket
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from pathlib import Path

import pytest
from click.testing import CliRunner
from conftest import StartService, wait_until
from fakes.pisugar import create_fake_pisugar

from radium226.jean_loup.app.command import cli
from radium226.jean_loup.app.common.dates import format_date
from radium226.jean_loup.app.common.systemd import notify_ready

JSON = {"Content-Type": "application/json"}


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
def website(tmp_path: Path, start_service: StartService) -> Website:
    create_fake_pisugar(tmp_path)
    for name in ("Camera", "PiSugar", "Hotspot"):
        start_service(name, f"fakes.{name.lower()}", tmp_path)
    start_service("Controller", "radium226.jean_loup.app.controller", JEAN_LOUP_DATA_FOLDER=tmp_path)
    with socket.socket() as free_socket:
        free_socket.bind(("127.0.0.1", 0))
        port = free_socket.getsockname()[1]
    start_service(
        "Controller",  # The website has no socket of its own
        "radium226.jean_loup.app.website",
        JEAN_LOUP_DATA_FOLDER=tmp_path,
        JEAN_LOUP_WEBSITE_HOST="127.0.0.1",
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


def test_settings(website: Website) -> None:
    next_picture_at = format_date(datetime.now(UTC) + timedelta(hours=3))
    time_lapse = {"enabled": True, "intervalInMinutes": 1500, "firstPictureAt": next_picture_at}
    expected = {"enabled": True, "intervalInMinutes": 1500, "nextPictureAt": next_picture_at}
    assert website.call("PUT", "time-lapse", time_lapse) == expected
    assert website.call("GET", "time-lapse") == expected

    hotspot = {"enabled": True, "name": "Balcony", "password": "tomatoes"}
    assert website.call("PUT", "hotspot", hotspot) == hotspot
    status, body = website.request("PUT", "/api/hotspot", hotspot | {"password": "short"})
    assert (status, json.loads(body)["error"]) == (HTTPStatus.BAD_REQUEST, "InvalidPassword")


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


def test_the_command(website: Website) -> None:
    def run(*args: str) -> str:
        result = CliRunner().invoke(cli, args)
        assert result.exit_code == 0, result.output
        return result.output

    path = run("take-picture").strip()
    assert run("list-pictures").strip() == path
    assert "every 90 minutes" in run("start-time-lapse", "--interval", "90")
    run("set-hotspot", "--name", "Balcony", "--password", "tomatoes")
    status = run("status")
    assert "87 %" in status
    assert "Balcony" in status
    assert "disabled" in run("stop-time-lapse")
    assert website.call("GET", "time-lapse") == {"enabled": False, "intervalInMinutes": 90}

    result = CliRunner().invoke(cli, ["set-hotspot", "--password", "short"])
    assert result.exit_code == 1
    assert "InvalidPassword" in result.output
