# App

The application: it takes the pictures, shows them on a website, and powers the machine off between two pictures.

It's installed in the [system](../system/) as an Arch Linux package: see its [`PKGBUILD`](../packages/jean-loup/PKGBUILD), which also lists its dependencies.

```bash
mise run start # Starts everything on this computer, with fake devices: http://localhost:8080
mise run build # Creates the wheel and the sdist in server/dist/, with the UI
mise run clean # Removes what is built

mise run check:ui # The types, the code and the format of the UI
mise x -- uv run --directory server pytest
```

There are two projects:

* [`server`](./server/): the Python package, with the services, the API of the website and the `jean-loup` command
* [`ui`](./ui/): the interface of the website, in React and TypeScript. The Python package contains the files that it builds, so the machine doesn't need Node.js

## Organization

Five services, which only talk to each other through [varlink](https://varlink.org/), and two programs which call the controller:

```
website ─┐                 ┌─> camera
         ├─> controller ───┼─> pisugar
command ─┘                 ├─> wifi-hotspot
                           ├─> wifi-client
                           └─> systemd (power off)
```

| Package | Program | Role | Rights |
| --- | --- | --- | --- |
| [`camera`](./server/src/radium226/jean_loup/app/camera/) | `jean-loup-camera` | Takes a picture with `rpicam-still` | Its own user, which can only use the camera |
| [`pisugar`](./server/src/radium226/jean_loup/app/pisugar/) | `jean-loup-pisugar` | The [PiSugar 3](https://github.com/PiSugar): battery, clock, alarm, button | Its own user, which can only use the I2C bus |
| [`wifi_hotspot`](./server/src/radium226/jean_loup/app/wifi_hotspot/) | `jean-loup-wifi-hotspot` | Creates a Wi-Fi network with `hostapd` | Its own user, which can only change the network |
| [`wifi_client`](./server/src/radium226/jean_loup/app/wifi_client/) | `jean-loup-wifi-client` | Joins a Wi-Fi network with `wpa_supplicant` | Its own user, which can only change the network |
| [`controller`](./server/src/radium226/jean_loup/app/controller/) | `jean-loup-controller` | The only one which decides: schedule, pictures, settings, power off | `root`, but it can only write in `/data/app` and set the clock |
| [`website`](./server/src/radium226/jean_loup/app/website/) | `jean-loup-website` | The API, and the files of the [`ui`](./ui/) | Its own user, which can call the controller, and read the pictures and the logs |
| [`command`](./server/src/radium226/jean_loup/app/command/) | `jean-loup` | The same actions from a terminal | The ones of the user, who has to be in the `jean-loup` group |

[`common`](./server/src/radium226/jean_loup/app/common/) is what they share, and [`systemd`](./server/systemd/) contains their units.

* The programs of the services are in `/usr/lib/jean-loup/`, and explain their options with `--help`. The unit of `wifi-client` is `jean-loup-wifi-client`. They are all part of `jean-loup.target`, so `systemctl restart jean-loup.target` restarts the whole application
* Each service listens on `/run/jean-loup/<interface>`. systemd creates these sockets, so the camera, the Wi-Fi hotspot and the Wi-Fi client are only started when they are needed
* Its interface is in the `.varlink` file of its package. `varlinkctl` can call it: `varlinkctl call /run/jean-loup/radium226.JeanLoup.Camera radium226.JeanLoup.Camera.TakePicture '{}'`
* The settings page shows the last lines of their logs. The website reads them itself with `journalctl`, so they are also there when the controller has failed. On the machine: `journalctl --unit='jean-loup-*'`
* The photo page shows whether the camera is connected, and asks again every second. The service knows it immediately, because Linux only gives a driver to the sensor when it answers. Linux only looks for the camera (a Camera Module 2) when it starts, so the service also tells its driver to try again: every 2 seconds while the photo page is open, and before each picture. But it's safer to power off the machine first, because a ribbon cable isn't made to be plugged while it's on. A camera which is unplugged is only noticed when a picture fails
* When a device is missing, the methods return an error but the service doesn't fail, because a service which has failed cancels an [upgrade](../system/README.md)

## What it does

When the machine starts, the controller compares the time with the alarm of the PiSugar. If it was less than 10 minutes ago, and the machine was off at this time, the alarm has started it. Otherwise, somebody has. Then:

1. If a picture is due, even very late, it saves the date of the next one and sets the alarm. Only then, it takes the picture
2. If the alarm has started the machine, it powers off, even if the camera has failed
3. If somebody has, it stays on, turns on the Wi-Fi hotspot and the Wi-Fi client if they are enabled, and takes the next pictures when their time comes

* If several pictures were missed, only one is taken
* If the PiSugar still doesn't respond after 15 seconds, the machine never powers off by itself: nothing would start it again
* The alarm has no date. When the interval is longer than a day, the machine also starts on the days without any picture, and powers off at once
* The machine only powers off by itself 10 seconds after the end of the boot, so that an upgrade is confirmed before
* The power is cut by the PiSugar at the very end, once the disks are read-only: see [`cut-power.shutdown`](./server/systemd/cut-power.shutdown)

The button of the PiSugar takes a picture (one tap), starts the time-lapse with the first picture after one interval (long tap), or stops it (two taps). The LEDs of the PiSugar [confirm it](#leds). What was done with the button before the controller started is ignored, as it may be what turned the machine on.

The PiSugar also has a power button. Held for more than 2 seconds, it asks the controller to power off, like the website does, instead of cutting the power while the SD card is being written. This is the [soft shutdown](https://github.com/PiSugar/pisugar-doc/blob/HEAD/docs/product-wiki/battery/pisugar3/pisugar-3-i2c.md) of the PiSugar 3, which is enabled once the controller follows the buttons: before, it still cuts the power.

### LEDs

The LEDs of the PiSugar normally show its battery. After a press on a button, they show what has been done:

| Button | LEDs |
| --- | --- |
| One tap | All of them blink once, then stay on for one second when the picture is saved |
| Long tap | They turn on one by one |
| Two taps | They turn off one by one |
| Power button | The two in the middle blink while the machine powers off |
| Any of them, when it has failed | All of them blink quickly, 5 times |

The green LED of the Raspberry Pi itself is dimmed to 10 %, and no longer shows when the SD card is used, except during the first seconds of the start. To change it until the next reboot, write in `/sys/class/leds/ACT/trigger`: `none` turns it off, and `actpwr` is the normal behaviour.

### Firmware of the PiSugar

The PiSugar has its own program, its firmware. A new one is in the `pisugar-firmware` package, but it's only installed when somebody asks for it: neither the packages, nor `upgrade-system`, `update-inplace` or a start do it.

```bash
jean-loup pisugar-firmware        # Shows the installed version and the available one
jean-loup update-pisugar-firmware # Installs the available one
```

The settings page has a button for it too, when there is a newer version. It asks for a confirmation, then shows the progress, which is still there when the page is opened again or on another device. The website has no login: whoever can open it can start the update, but the machine still refuses it when it isn't safe.

> [!WARNING]
> The old version can't be installed again, because PiSugar doesn't publish it. The update from 1.3.4 to 1.4.5 has worked on a real PiSugar 3: it took 30 seconds, and the Raspberry Pi kept its power. But nobody knows what happens with another version, so stay near the machine.

* It's refused when the installed version is the same or newer, when the charger isn't plugged in, when the battery is below 50 %, or during the start
* In the meantime, the machine takes no picture for the time-lapse and refuses to power off from the website, the command, the buttons or the time-lapse. But `systemctl poweroff` still works: don't use it
* The PiSugar service runs `pisugar-programmer`, the official program, and refuses everything else until the end. If the PiSugar doesn't restart after one minute, the service gives up, and nothing has been written. After that, it never stops the program
* Then the controller gives the time and the alarm back to the PiSugar

If the update is interrupted, the PiSugar has no firmware anymore, but it can still receive one: `jean-loup pisugar-firmware` says it, and `update-pisugar-firmware` repairs it, without checking the charger and the battery, which are unknown. If the PiSugar doesn't respond at all, press its reset button, then try again. Nobody has tried either of them yet, nor whether a PiSugar without any firmware still powers the Raspberry Pi.

## History

The history page of the website, and `jean-loup list-events`, show what the machine has done while nobody was looking: when it was powered on and off, each picture, each change of the settings, the upgrades, the failures, the devices which join or leave the hotspot, and who uses SSH. When the alarm has only started the machine for a picture, it's only one line, which opens to show the details.

* Unlike the logs, it's made for the person who takes care of the plant, and it's kept: the oldest events are only deleted after 10,000 of them, which is about 4 months with one picture per hour
* The controller writes each event at the end of `events.jsonl`, one JSON object per line. A line which is damaged by a power cut is ignored. An event which can't be written never prevents a picture or a power off
* When the last event before a start isn't a power off, the machine has stopped unexpectedly, for example because of an empty battery. The date of this event is the last one of `last-run.json`, so it can be 5 minutes early
* A power off which comes from the system itself, like `systemctl poweroff` or a reboot, has no source
* `upgrade-system` writes which slot it has upgraded in `/data/system/last-upgrade`. After the reboot, the controller compares it with the slot which is running: this is how it knows whether the upgrade was cancelled
* The controller looks at the devices of the hotspot every 10 seconds. They also leave it for a moment when they sleep, so they are only seen as disconnected after one minute
* For SSH, [PAM](../system/README.md#ssh) calls the controller at the start and at the end of each session. The ones which follow each other are only one line on the website, because `update-inplace` makes many of them
* The passwords of the networks are never in the events
* The website and the command call the controller in the same way, which makes the difference thanks to the user of the program

## Wi-Fi hotspot and Wi-Fi client

The *hotspot* creates a network, and the *client* joins one, like the one of a house. Both have the same settings and the same methods, and they can be on at the same time:

* They share one card, which can only use one channel at a time. So when the client finds its network, the controller restarts the hotspot on the same channel
* The client only looks for the networks in 2.4 GHz, on the channels 1 to 11, because the hotspot isn't allowed on the other ones in some countries
* The hotspot never waits for the client: it's how a wrong password can be corrected. When both are disabled, only the [settings partition](#files) can enable them again
* The settings page lists the devices which are connected to the hotspot, with their name when they give it. `jean-loup list-wifi-hotspot-devices` also does
* In the interfaces, `enabled` is what is asked, and `state` is what really happens

The website is at `http://jean-loup.local`, through the hotspot and through the network of the house. The devices which don't support it (see [below](#jean-louplocal-is-not-found)) can use the address instead: `http://10.42.0.1` with the hotspot, or the one shown by `jean-loup status` and by the box. It has no password of its own: whoever is on the same network can use it. So neither the website nor the controller ever gives the passwords of the networks, only whether there is one.

### `jean-loup.local` is not found

Names in `.local` are not given by the box: the computer asks the whole network, with mDNS, and Jean-Loup replies by itself. Phones, macOS and Windows do it without any configuration. On Linux, it may be disabled. With `systemd-resolved`:

```bash
resolvectl mdns                       # Says "no" for the Wi-Fi card when it's disabled
sudo resolvectl mdns <Wi-Fi card> yes # Until the computer is restarted or connected again
```

To keep it:

* With `systemd-networkd`, add `MulticastDNS=yes` in the `[Network]` section of the `.network` file of the card
* With NetworkManager, run `nmcli connection modify <name> connection.mdns yes`, then connect again

`MulticastDNS=` also has to be `yes` in `resolved.conf`, which is the default. If the computer has a firewall, it has to accept UDP on the port 5353. A VPN or the "guest" network of a box may also separate the devices.

## Files

They are in `/data/app`, which survives the upgrades:

* `settings.json`: the settings, with the date of the next picture
* `last-run.json`: the last time when the machine was on. It's saved every 5 minutes, and as soon as the time of the alarm has passed
* `events.jsonl`: the [history](#history)
* `last-upgrade`: the last upgrade which is already in the history
* `pictures/` and `thumbnails/`: named with their UTC time. Nothing is ever deleted: when there are less than 100 MB left, the pictures stop, and the website says it
* `videos/`: the last video, which is only made again after a new picture

The first settings come from the [settings partition](../system/README.md#settings), in `/settings/settings.json`. They replace the current ones when this file is new or has changed. Everything is optional:

```json
{
    "timeLapse": { "enabled": true, "intervalInMinutes": 1440 },
    "wifiHotspot": { "name": "Jean-Loup", "password": "at least 8 characters" },
    "wifiClient": { "name": "Home", "password": "at least 8 characters" }
}
```

## Update a machine

`mise run update-inplace` builds the application and installs it on a machine which is already running, then reboots it and waits until the new version is confirmed. It takes the address of the machine as an argument (`jean-loup.local` by default), and needs a [key for SSH](../system/README.md#ssh).

It also installs the package of the [firmware of the PiSugar](#firmware-of-the-pisugar), but not the firmware itself.

It doesn't change the slot which is running, but [the other one](../system/README.md#upgrade), which it overwrites. So if the new version doesn't start, the machine goes back to the old one by itself. The pictures and the settings are kept.

If the key isn't the default one, give the options of SSH in a `mise.local.toml`:

```toml
[env]
JEAN_LOUP_SSH_OPTIONS = "-i ~/.ssh/other-key"
```

## Tests

The tests start the real services, on their real sockets. The devices are replaced by the programs of [`tests/fakes`](./server/tests/fakes/), which have the same varlink interfaces and are also the ones of `mise run start`. They never call the systemd of this computer, and never read its logs.

What needs a real system (users, Wi-Fi, I2C, power off) is tested in QEMU: see [`system`](../system/README.md#tests).

`mise run start` only accepts this computer. To open the website from another one, for example through a VPN, give all the addresses in a `mise.local.toml`, which git ignores:

```toml
[env]
JEAN_LOUP_WEBSITE_HOSTS = "127.0.0.1 10.0.0.1"
```

To work on the UI, run `mise run start`, then `npm run dev` in [`ui`](./ui/): it's refreshed at each change. `npm run fix` formats it.
