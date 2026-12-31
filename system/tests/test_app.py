"""The application, with its real services."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from conftest import StartMachine
from machine import Machine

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


def call_api(machine: Machine, method: str, path: str, content: object = None) -> object:
    body = "" if method == "GET" else f"--json '{json.dumps(content or {})}'"
    return json.loads(machine.run(f"curl --silent --show-error -X {method} {body} http://localhost/api/{path}"))


def list_pictures(machine: Machine) -> list[str]:
    return [Path(path).name for path in machine.run("jean-loup list-pictures").splitlines()]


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
    video = call_api(machine, "POST", "video")
    assert isinstance(video, dict)
    assert machine.run(f"curl --silent http://localhost{video['url']} | head -c 8 | tail -c 4") == "ftyp"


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

    # Each service only has what it needs
    services = "camera pisugar website"
    users = machine.run(f"for name in {services}; do systemctl show --value -p User jean-loup-$name; done")
    assert users.splitlines() == ["jean-loup-camera", "jean-loup-pisugar", "jean-loup-website"]
    camera_socket = "/run/jean-loup/io.github.radium226.JeanLoup.Camera"
    machine.run(f"! setpriv --reuid=jean-loup-website --regid=jean-loup --clear-groups test -w {camera_socket}")

    # What systemd runs at the very end
    control = "python -c 'from radium226.jean_loup.app.pisugar.smbus import I2CDevice as D; d = D(0, 0x57).__enter__();"
    machine.run(f"{control} d.write(2, 0xFF)'")
    cut_power = "JEAN_LOUP_I2C_BUS=0 /usr/lib/systemd/system-shutdown/jean-loup-cut-power"
    machine.run(f"{cut_power} reboot")
    assert machine.run(f"{control} print(d.read(2))'") == str(0b1111_1111)
    machine.run(f"{cut_power} poweroff")
    assert machine.run(f"{control} print(d.read(2), d.read(9))'") == f"{0b1101_1111} 10"


def test_hotspot(start_machine: StartMachine) -> None:
    machine = start_machine()
    machine.wait_for_login()
    assert machine.wait_for_end_of_boot() == "running"
    machine.run("mkdir -p /data/system/pacman/gnupg")
    machine.run("pacman-key --init &>/dev/null && pacman-key --populate archlinuxarm &>/dev/null", 300)
    machine.run("pacman -Sy --cachedir /data --noconfirm wpa_supplicant dhcpcd &>/dev/null", 300)

    # Two Wi-Fi cards: the first one is the one of the machine, and the other one is in a phone
    machine.run("modprobe mac80211_hwsim radios=2 && udevadm settle && ip netns add phone")
    machine.run("iw phy $(basename $(readlink -f /sys/class/net/wlan1/phy80211)) set netns name phone")

    # The simulated cards of Linux 7.4 lose some packets when they encrypt them in the fast path of the kernel. It's not
    # used when the packets can be fragmented, even if they are all smaller than that
    machine.run("iw phy phy0 set frag 2346 && ip netns exec phone iw phy phy1 set frag 2346")

    # The first password comes from the settings partition
    settings = json.dumps({"hotspot": {"name": "Balcony", "password": "tomatoes"}})
    machine.run(f"mount -o remount,rw /settings && echo '{settings}' >/settings/settings.json")
    machine.run("mount -o remount,ro /settings && systemctl restart jean-loup-controller")
    machine.run("until iw dev ap0 info | grep -q 'ssid Balcony'; do sleep 1; done")

    assert not connect_phone(machine, "Balcony", "potatoes")
    assert connect_phone(machine, "Balcony", "tomatoes")
    machine.run("ip netns exec phone dhcpcd --ipv4only --oneshot --waitip=4 --nohook resolv.conf wlan1", 90)
    phone = machine.run("ip netns exec phone ip -json -4 addr show wlan1")
    phone_address = json.loads(phone)[0]["addr_info"][0]["local"]
    assert phone_address.startswith("10.42.0.")
    assert phone_address != HOTSPOT_ADDRESS
    assert machine.run("ip netns exec phone ip route show default") == ""

    # http://jean-loup.local
    mdns_query = MDNS_QUERY.replace("ADDRESS", repr(phone_address))
    assert machine.run(f"ip netns exec phone python - <<'EOF'{mdns_query}EOF").split()[-1] == HOTSPOT_ADDRESS
    assert "Jean-Loup" in machine.run(f"ip netns exec phone curl --silent --max-time 20 http://{HOTSPOT_ADDRESS}")

    # The password is changed on the website, which can still reply before the hotspot restarts
    hotspot = json.dumps({"enabled": True, "name": "Balcony", "password": "cucumbers"})
    url = f"http://{HOTSPOT_ADDRESS}/api/hotspot"
    reply = machine.run(f"ip netns exec phone curl --silent --max-time 20 -X PUT --json '{hotspot}' {url}")
    assert json.loads(reply) == json.loads(hotspot)
    machine.run("sleep 5; until iw dev ap0 info | grep -q 'ssid Balcony'; do sleep 1; done")
    assert not connect_phone(machine, "Balcony", "tomatoes")
    assert connect_phone(machine, "Balcony", "cucumbers")


def connect_phone(machine: Machine, name: str, password: str) -> bool:
    """Return whether the phone is connected to the network."""
    machine.run("pkill -x wpa_supplicant; until ! pgrep -x wpa_supplicant; do sleep 1; done")
    machine.run(f"wpa_passphrase {name} {password} >phone.conf")
    machine.run("ip netns exec phone wpa_supplicant -B -i wlan1 -c phone.conf -f phone.log")
    is_connected = "ip netns exec phone iw dev wlan1 link | grep -q '^Connected'"
    is_accepted = "grep -q 'CTRL-EVENT-CONNECTED' phone.log"
    exit_code = machine.run(
        f"for _ in $(seq 20); do {is_accepted} && {is_connected} && break; sleep 1; done; {is_accepted}; echo $?"
    ).split()[-1]
    machine.run("rm phone.log")
    return exit_code == "0"
