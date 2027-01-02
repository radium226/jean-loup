"""The application, with its real services."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from conftest import StartMachine
from machine import MACHINE_TYPE, Machine
from radium226.jean_loup.system_builder.machine_types import RASPBERRY_PI

HOTSPOT_ADDRESS = "10.42.0.1"

MDNS_QUERY = """
import socket
name = b"".join(bytes([len(part)]) + part for part in (b"jean-loup", b"local"))
query = bytes([0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0]) + name + bytes([0, 0, 1, 0, 1])
client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
client.settimeout(10)
client.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ADDRESS))
client.sendto(query, ("224.0.0.251", 5353))
print(socket.inet_ntoa(client.recv(1000)[-4:]))
"""

needs_simulated_pisugar = pytest.mark.skipif(
    MACHINE_TYPE is RASPBERRY_PI,
    reason="linux-rpi doesn't have i2c-stub, and the Raspberry Pi has no clock for the alarms without its PiSugar",
)


def call_api(machine: Machine, method: str, path: str, content: object = None) -> object:
    body = "" if method == "GET" else f"--json '{json.dumps(content or {})}'"
    return json.loads(machine.run(f"curl --silent --show-error -X {method} {body} http://localhost/api/{path}"))


def describe_events(machine: Machine) -> list[str]:
    """Return the events without their dates, from the oldest."""
    return [line[21:] for line in machine.run("jean-loup list-events").splitlines()]


def list_pictures(machine: Machine) -> list[str]:
    return [Path(path).name for path in machine.run("jean-loup list-pictures").splitlines()]


# Changes the registers of the simulated PiSugar
CONTROL = "python -c 'from radium226.jean_loup.app.pisugar.smbus import I2CDevice as D; d = D(0, 0x57).__enter__();"


def check_firmware_update(machine: Machine) -> None:
    # The firmware of the PiSugar is there, but only installed on request, and with the charger. Its program accepts it
    assert machine.run("jean-loup pisugar-firmware").splitlines()[0] == "Installed: 1.3.4"
    assert "To install it" in machine.run("jean-loup pisugar-firmware")
    assert "charger" in machine.run("! jean-loup update-pisugar-firmware --yes 2>&1")
    machine.run("pisugar-programmer --check /usr/lib/pisugar-firmware/pisugar-3-ota.zip | grep 'All images passed'")

    refusal = {"error": "FirmwareUpdateRefused", "reason": "not_plugged_in"}
    assert call_api(machine, "POST", "pisugar-firmware/update") == refusal

    # Here, the PiSugar never restarts. The real program only waits for it, so the service can give up
    machine.run(f"{CONTROL} d.write(2, 0b1110_0000)'")  # The charger is plugged in
    assert "nothing has been written" in machine.run("! jean-loup update-pisugar-firmware --yes 2>&1", 120)
    assert machine.run("jean-loup pisugar-firmware").splitlines()[0] == "Installed: 1.3.4"


@needs_simulated_pisugar
def test_time_lapse_over_several_days(simulated_image: Path, start_machine: StartMachine) -> None:
    machine = start_machine(simulated_image)
    machine.wait_for_login()
    machine.power_off()  # It was only started to create its disk, at the time of this computer

    # Somebody starts the machine: nothing is due, so it stays on
    first_day = datetime(2028, 3, 1, 10, tzinfo=UTC)
    machine.start(first_day)
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"
    time_lapse = {"enabled": True, "intervalInMinutes": 25 * 60, "firstPictureAt": "2028-03-02T10:00:00Z"}
    call_api(machine, "PUT", "time-lapse", time_lapse)
    assert list_pictures(machine) == []
    machine.run("systemctl poweroff --no-block")
    machine.wait_for_power_off()

    # The alarm starts it. The boot is slow, but the picture isn't lost
    machine.start(first_day + timedelta(days=1, seconds=90))
    machine.wait_for_power_off(400)

    # The next picture is the day after, at 11:00. But the alarm has no date, so it already starts the machine an hour
    # later. Nothing is due: it powers off without any picture
    machine.start(first_day + timedelta(days=1, hours=1, seconds=5))
    machine.wait_for_power_off(400)

    machine.start(first_day + timedelta(days=2, hours=1, seconds=5))
    machine.wait_for_power_off(400)

    # Somebody starts the machine: it stays on, and the website shows the pictures
    machine.start(first_day + timedelta(days=2, hours=4))
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"
    pictures = list_pictures(machine)
    assert [picture[:13] for picture in pictures] == ["2028-03-02T10", "2028-03-03T11"]
    assert all(picture.endswith("time_lapse.jpg") for picture in pictures)
    expected = {"enabled": True, "intervalInMinutes": 25 * 60, "nextPictureAt": "2028-03-04T12:00:00Z"}
    assert call_api(machine, "GET", "time-lapse") == expected
    events = describe_events(machine)
    # Before, there are the ones of when its disk was created, and it was already powered off before the end of its boot
    assert "stopped unexpectedly" not in events
    assert events[-12:] == [
        "powered on (source: somebody)",
        "time lapse started (source: website, intervalInMinutes: 1500)",
        "powered off",
        "powered on (source: alarm)",
        f"picture taken (source: time_lapse, pictureId: {pictures[0].removesuffix('.jpg')})",
        "powered off (source: time_lapse)",
        "powered on (source: alarm)",
        "powered off (source: time_lapse)",
        "powered on (source: alarm)",
        f"picture taken (source: time_lapse, pictureId: {pictures[1].removesuffix('.jpg')})",
        "powered off (source: time_lapse)",
        "powered on (source: somebody)",
    ]
    video = call_api(machine, "POST", "video")
    assert isinstance(video, dict)
    assert machine.run(f"curl --silent http://localhost{video['url']} | head -c 8 | tail -c 4") == "ftyp"


@needs_simulated_pisugar
def test_website_and_pisugar(simulated_image: Path, start_machine: StartMachine) -> None:
    machine = start_machine(simulated_image)
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"

    assert "Jean-Loup" in machine.run("curl --silent http://localhost")
    status = call_api(machine, "GET", "status")
    assert isinstance(status, dict)
    assert status["batteryPercentage"] == 87

    picture = call_api(machine, "POST", "pictures")
    assert isinstance(picture, dict)
    assert machine.run(f"curl --silent http://localhost{picture['url']} | head -c 3 | base64") == "/9j/"

    logs = call_api(machine, "GET", "logs?service=camera")
    assert isinstance(logs, list)
    assert {line["service"] for line in logs} == {"camera"}

    check_firmware_update(machine)

    # Each service only has what it needs
    services = "camera pisugar website"
    users = machine.run(f"for name in {services}; do systemctl show --value -p User jean-loup-$name; done")
    assert users.splitlines() == ["jean-loup-camera", "jean-loup-pisugar", "jean-loup-website"]
    camera_socket = "/run/jean-loup/radium226.JeanLoup.Camera"
    machine.run(f"! setpriv --reuid=jean-loup-website --regid=jean-loup --clear-groups test -w {camera_socket}")

    # Only the command is for the users
    assert machine.run("ls /usr/bin/jean-loup*") == "/usr/bin/jean-loup"
    programs = ["camera", "controller", "pisugar", "website", "wifi-client", "wifi-hotspot"]
    assert machine.run("ls -1 /usr/lib/jean-loup").split() == programs

    # The whole application restarts, then the services start again when they are needed
    # systemctl only waits for the target, and not for the units which are part of it
    machine.run("systemctl stop jean-loup.target")
    machine.run("until ! systemctl list-units --plain --no-legend 'jean-loup*' | grep .; do sleep 1; done")
    machine.run("systemctl start jean-loup.target && systemctl restart jean-loup.target")
    machine.run("systemctl is-active jean-loup.target jean-loup-website.service jean-loup-camera.socket")
    assert isinstance(call_api(machine, "POST", "pictures"), dict)
    assert machine.run("systemctl --failed --quiet") == ""

    # What systemd runs at the very end
    machine.run(f"{CONTROL} d.write(2, 0xFF)'")
    cut_power = "JEAN_LOUP_I2C_BUS=0 /usr/lib/systemd/system-shutdown/jean-loup-cut-power"
    machine.run(f"{cut_power} reboot")
    assert machine.run(f"{CONTROL} print(d.read(2))'") == str(0b1111_1111)
    machine.run(f"{cut_power} poweroff")
    assert machine.run(f"{CONTROL} print(d.read(2), d.read(9))'") == f"{0b1101_1111} 10"

    # The application has been restarted, but not the machine
    kinds = [" ".join(line.split()[:2]) for line in describe_events(machine)]
    assert kinds[-4:] == ["powered on", "picture taken", "firmware failed", "picture taken"]
    assert "stopped unexpectedly" not in kinds
    machine.cut_power()
    machine.start()
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"
    assert describe_events(machine)[-2:] == ["stopped unexpectedly", "powered on (source: somebody)"]


def test_wifi_hotspot(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"
    # The website shows the logs. This machine has no PiSugar, which is a problem
    logs_url = "http://localhost/api/logs?service=controller"
    machine.run(f"until curl --silent '{logs_url}' | grep -q 'it stays on'; do sleep 1; done", 60)
    logs = call_api(machine, "GET", "logs?service=controller")
    assert isinstance(logs, list)
    assert any(line["isProblem"] and "The PiSugar doesn't respond" in line["message"] for line in logs)
    add_wifi_cards(machine, "phone")

    # The first password comes from the settings partition
    settings = json.dumps({"wifiHotspot": {"name": "Balcony", "password": "tomatoes"}})
    machine.run(f"mount -o remount,rw /settings && echo '{settings}' >/settings/settings.json")
    machine.run("mount -o remount,ro /settings && systemctl restart jean-loup-controller")
    machine.run("until iw dev ap0 info | grep -q 'ssid Balcony'; do sleep 1; done")

    assert not connect_phone(machine, "Balcony", "potatoes")
    assert connect_phone(machine, "Balcony", "tomatoes")
    machine.run(
        "ip netns exec phone dhcpcd --ipv4only --oneshot --waitip=4 --nohook resolv.conf --hostname=Pixel-9 wlan1", 90
    )
    phone = machine.run("ip netns exec phone ip -json -4 addr show wlan1")
    phone_address = json.loads(phone)[0]["addr_info"][0]["local"]
    assert phone_address.startswith("10.42.0.")
    assert phone_address != HOTSPOT_ADDRESS
    assert machine.run("ip netns exec phone ip route show default") == ""
    assert machine.run("jean-loup list-wifi-hotspot-devices").endswith(f"{phone_address} Pixel-9")

    device_event = f"device connected (name: Pixel-9, address: {phone_address})"
    machine.run(f"until jean-loup list-events | grep -qF '{device_event}'; do sleep 1; done")

    # http://jean-loup.local. Another machine with the same name must not change it, even if it's on the real network
    assert machine.run("journalctl -b -u systemd-resolved --output=cat | grep -i conflict || true") == ""
    mdns_query = MDNS_QUERY.replace("ADDRESS", repr(phone_address))
    assert machine.run(f"ip netns exec phone python - <<'EOF'{mdns_query}EOF").split()[-1] == HOTSPOT_ADDRESS
    assert "Jean-Loup" in machine.run(f"ip netns exec phone curl --silent --max-time 20 http://{HOTSPOT_ADDRESS}")

    # The password is changed on the website, which can still reply before the hotspot restarts
    hotspot = json.dumps({"enabled": True, "name": "Balcony", "password": "cucumbers"})
    url = f"http://{HOTSPOT_ADDRESS}/api/wifi-hotspot"
    reply = machine.run(f"ip netns exec phone curl --silent --max-time 20 -X PUT --json '{hotspot}' {url}")
    assert json.loads(reply) == {"enabled": True, "name": "Balcony", "hasPassword": True}
    machine.run("sleep 5; until iw dev ap0 info | grep -q 'ssid Balcony'; do sleep 1; done")
    assert not connect_phone(machine, "Balcony", "tomatoes")
    assert "Pixel-9" not in machine.run("jean-loup list-wifi-hotspot-devices")
    assert connect_phone(machine, "Balcony", "cucumbers")


def test_wifi_client_and_hotspot(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"
    add_wifi_cards(machine, "phone", "house")
    machine.run("ip netns exec house ip address add 192.168.50.1/24 dev wlan2")
    start_house(machine, channel=11)
    dnsmasq = "dnsmasq --port=0 --interface=wlan2 --dhcp-range=192.168.50.10,192.168.50.20"
    machine.run(f"ip netns exec house {dnsmasq}")

    # With a wrong password, the hotspot still works
    machine.run("jean-loup set-wifi-hotspot --name Balcony --password tomatoes")
    machine.run("jean-loup set-wifi-client --name House --password potatoes")
    wait_for_wifi_client(machine, "House (wrong password)")
    assert connect_phone(machine, "Balcony", "tomatoes")

    # Both work at the same time, on the channel of the house
    machine.run("jean-loup set-wifi-client --password cucumbers")
    wait_for_wifi_client(machine, "House (connected, 192.168.50.")
    wait_for_wifi_hotspot(machine, channel=11)
    address = machine.run("jean-loup status | sed -n 's/^Wi-Fi client:.*connected, \\(.*\\))$/\\1/p'").strip()
    assert "Jean-Loup" in machine.run(f"ip netns exec house curl --silent --max-time 20 http://{address}")
    mdns_query = MDNS_QUERY.replace("ADDRESS", "'192.168.50.1'")
    assert machine.run(f"ip netns exec house python - <<'EOF'{mdns_query}EOF").split()[-1] == address
    assert connect_phone(machine, "Balcony", "tomatoes")
    machine.run("ip netns exec phone dhcpcd --ipv4only --oneshot --waitip=4 --nohook resolv.conf wlan1", 90)
    assert "Jean-Loup" in machine.run(f"ip netns exec phone curl --silent --max-time 20 http://{HOTSPOT_ADDRESS}")
    assert "Jean-Loup" in machine.run(f"ip netns exec house curl --silent --max-time 20 http://{address}")

    # The network of the house disappears, then comes back on another channel
    machine.run("kill $(cat house.pid)")
    wait_for_wifi_client(machine, "House (connecting)")
    wait_for_wifi_hotspot(machine, channel=11)
    start_house(machine, channel=1)
    wait_for_wifi_client(machine, "House (connected, 192.168.50.")
    wait_for_wifi_hotspot(machine, channel=1)

    machine.run("jean-loup set-wifi-client --disabled")
    wait_for_wifi_client(machine, "disabled")
    machine.run("until iw dev wlan0 link | grep -q 'Not connected'; do sleep 1; done")
    wait_for_wifi_hotspot(machine, channel=1)
    assert machine.run("systemctl --failed --quiet") == ""

    # They can look whether the Wi-Fi is blocked
    units = "-u jean-loup-wifi-client -u jean-loup-wifi-hotspot"
    assert machine.run(f"journalctl -b --output=cat {units} | grep 'rfkill: Cannot' | sort | uniq -c") == ""


def add_wifi_cards(machine: Machine, *owners: str) -> None:
    """Simulate the Wi-Fi card of the machine, and the ones of other devices, which each have their own network."""
    machine.run("mkdir -p /data/system/pacman/gnupg")
    machine.run("pacman-key --init &>/dev/null && pacman-key --populate archlinuxarm &>/dev/null", 300)
    machine.run("pacman -Sy --cachedir /data --noconfirm dhcpcd dnsmasq &>/dev/null", 900)

    # The simulated cards of Linux 7.4 lose some packets when they encrypt them in the fast path of the kernel. It's not
    # used when the packets can be fragmented, even if they are all smaller than that
    machine.run(f"modprobe mac80211_hwsim radios={len(owners) + 1} && udevadm settle && iw phy phy0 set frag 2346")
    for index, owner in enumerate(owners, start=1):
        machine.run(f"ip netns add {owner} && iw phy phy{index} set netns name {owner}")
        machine.run(f"ip netns exec {owner} iw phy phy{index} set frag 2346")


def start_house(machine: Machine, channel: int) -> None:
    security = "wpa=2\nwpa_key_mgmt=WPA-PSK\nrsn_pairwise=CCMP\nwpa_passphrase=cucumbers"
    config = f"interface=wlan2\nssid=House\nhw_mode=g\nchannel={channel}\n{security}\n"
    machine.run(f"printf '{config}' >house.conf")
    machine.run("ip netns exec house hostapd -B -P $PWD/house.pid house.conf")


def wait_for_wifi_client(machine: Machine, description: str) -> None:
    machine.run(f"until jean-loup status | grep -qF 'Wi-Fi client:  {description}'; do sleep 1; done", 120)


def wait_for_wifi_hotspot(machine: Machine, channel: int) -> None:
    machine.run(f"until iw dev ap0 info | grep -q 'channel {channel} '; do sleep 1; done", 60)


def connect_phone(machine: Machine, name: str, password: str) -> bool:
    """Return whether the phone is connected to the network."""
    # The machine has its own one
    machine.run("pkill -f phone.conf; until ! pgrep -f phone.conf; do sleep 1; done")
    machine.run(f"wpa_passphrase {name} {password} >phone.conf")
    machine.run("ip netns exec phone wpa_supplicant -B -i wlan1 -c phone.conf -f phone.log")
    is_connected = "ip netns exec phone iw dev wlan1 link | grep -q '^Connected'"
    is_accepted = "grep -q 'CTRL-EVENT-CONNECTED' phone.log"
    exit_code = machine.run(
        f"for _ in $(seq 20); do {is_accepted} && {is_connected} && break; sleep 1; done; {is_accepted}; echo $?"
    ).split()[-1]
    machine.run("rm phone.log")
    return exit_code == "0"
