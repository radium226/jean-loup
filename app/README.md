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

Four services, which only talk to each other through [varlink](https://varlink.org/), and two programs which only call the controller:

```
website ─┐                 ┌─> camera
         ├─> controller ───┼─> pisugar
command ─┘                 ├─> hotspot
                           └─> systemd (power off)
```

| Package | Program | Role | Rights |
| --- | --- | --- | --- |
| [`camera`](./server/src/radium226/jean_loup/app/camera/) | `jean-loup-camera` | Takes a picture with `rpicam-still` | Its own user, which can only use the camera |
| [`pisugar`](./server/src/radium226/jean_loup/app/pisugar/) | `jean-loup-pisugar` | The [PiSugar 3](https://github.com/PiSugar): battery, clock, alarm, button | Its own user, which can only use the I2C bus |
| [`hotspot`](./server/src/radium226/jean_loup/app/hotspot/) | `jean-loup-hotspot` | Starts `hostapd` | Its own user, which can only change the network |
| [`controller`](./server/src/radium226/jean_loup/app/controller/) | `jean-loup-controller` | The only one which decides: schedule, pictures, settings, power off | `root`, but it can only write in `/data/app` and set the clock |
| [`website`](./server/src/radium226/jean_loup/app/website/) | `jean-loup-website` | The API, and the files of the [`ui`](./ui/) | Its own user, which can call the controller and read the pictures |
| [`command`](./server/src/radium226/jean_loup/app/command/) | `jean-loup` | The same actions from a terminal | The ones of the user, who has to be in the `jean-loup` group |

[`common`](./server/src/radium226/jean_loup/app/common/) is what they share, and [`systemd`](./server/systemd/) contains their units.

* Each service listens on `/run/jean-loup/<interface>`. systemd creates these sockets, so the camera and the hotspot are only started when they are needed
* Its interface is in the `.varlink` file of its package. `varlinkctl` can call it: `varlinkctl call /run/jean-loup/io.github.radium226.JeanLoup.Camera io.github.radium226.JeanLoup.Camera.TakePicture '{}'`
* When a device is missing, the methods return an error but the service doesn't fail, because a service which has failed cancels an [upgrade](../system/README.md)

## What it does

When the machine starts, the controller compares the time with the alarm of the PiSugar. If it was less than 10 minutes ago, the alarm has started the machine. Otherwise, somebody has. Then:

1. If a picture is due, even very late, it saves the date of the next one and sets the alarm. Only then, it takes the picture
2. If the alarm has started the machine, it powers off, even if the camera has failed
3. If somebody has, it stays on, starts the hotspot if it's enabled, and takes the next pictures when their time comes

* If several pictures were missed, only one is taken
* If the PiSugar doesn't respond, the machine never powers off by itself: nothing would start it again
* The alarm has no date. When the interval is longer than a day, the machine also starts on the days without any picture, and powers off at once
* The machine only powers off by itself 10 seconds after the end of the boot, so that an upgrade is confirmed before
* The power is cut by the PiSugar at the very end, once the disks are read-only: see [`cut-power.shutdown`](./server/systemd/cut-power.shutdown)

The button of the PiSugar takes a picture (one tap), starts the time-lapse with the first picture after one interval (long tap), or stops it (two taps).

The hotspot has its own interface, so the machine can stay connected to another Wi-Fi. The website is then at `http://jean-loup.local`, or `http://10.42.0.1` for the phones which don't support it. It has no password of its own: whoever is on the same network can use it.

## Files

They are in `/data/app`, which survives the upgrades:

* `settings.json`: the settings, with the date of the next picture
* `pictures/` and `thumbnails/`: named with their UTC time. Nothing is ever deleted: when there are less than 100 MB left, the pictures stop, and the website says it
* `videos/`: the last video, which is only made again after a new picture

The first settings come from the [settings partition](../system/README.md#settings), in `/settings/settings.json`. They replace the current ones when this file is new or has changed. Everything is optional:

```json
{
    "timeLapse": { "enabled": true, "intervalInMinutes": 1440 },
    "hotspot": { "name": "Jean-Loup", "password": "at least 8 characters" }
}
```

## Tests

The tests start the real services, on their real sockets. The devices are replaced by the programs of [`tests/fakes`](./server/tests/fakes/), which have the same varlink interfaces and are also the ones of `mise run start`. They never call the systemd of this computer.

What needs a real system (users, Wi-Fi, I2C, power off) is tested in QEMU: see [`system`](../system/README.md#tests).

`mise run start` only accepts this computer. To open the website from another one, for example through a VPN, give all the addresses in a `mise.local.toml`, which git ignores:

```toml
[env]
JEAN_LOUP_WEBSITE_HOSTS = "127.0.0.1 10.0.0.1"
```

To work on the UI, run `mise run start`, then `npm run dev` in [`ui`](./ui/): it's refreshed at each change. `npm run fix` formats it.
