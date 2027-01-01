from radium226.jean_loup.app.wifi_hotspot.devices import Device, find_devices

STATIONS = """\
Station 02:00:00:00:01:00 (on ap0)
\tauthorized:\tyes
\tinactive time:\t177 ms
Station 02:00:00:00:05:00 (on ap0)
\tauthorized:\tno
\tinactive time:\t12 ms
Station 02:00:00:00:02:0a (on ap0)
\tinactive time:\t177 ms
\tauthorized:\tyes
Station 02:00:00:00:03:00 (on ap0)
\tauthorized:\tyes
"""

NETWORK_STATUS = {
    "Name": "ap0",
    "DHCPServer": {
        "Leases": [
            {"AddressString": "10.42.0.101", "Hostname": "Pixel-9", "HardwareAddress": [2, 0, 0, 0, 1, 0]},
            {"AddressString": "10.42.0.102", "HardwareAddress": [2, 0, 0, 0, 2, 10]},
            {"AddressString": "10.42.0.103", "Hostname": "has-left", "HardwareAddress": [2, 0, 0, 0, 4, 0]},
            {"AddressString": "10.42.0.104", "Hostname": "wrong-password", "HardwareAddress": [2, 0, 0, 0, 5, 0]},
        ]
    },
}


def test_only_the_connected_devices_are_listed() -> None:
    assert find_devices(STATIONS, NETWORK_STATUS) == [
        Device("02:00:00:00:01:00", "10.42.0.101", "Pixel-9"),
        Device("02:00:00:00:02:0a", "10.42.0.102"),
        Device("02:00:00:00:03:00"),
    ]


def test_nobody_has_ever_connected() -> None:
    assert find_devices("", {"Name": "ap0"}) == []
