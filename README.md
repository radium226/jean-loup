# Jean-Loup 🪴

Jean-Loup takes time-lapses of plants with a Raspberry Pi Zero 2 W.

> [!IMPORTANT]
> If you're watching this page from [the repo in GitHub](https://github.com/radium226/jean-loup), please note it's only a read-only mirror from [the repo in SourceHut](https://git.sr.ht/~radium226/jean-loup).
> You can follow the tickets in [this tracker](https://todo.sr.ht/~radium226/jean-loup).

## Status

The project is being rewritten from scratch:

* The base system boots in QEMU, but not on the Raspberry Pi yet
* The application is only a skeleton: it's installed in the system, but doesn't take pictures yet. The programs which take pictures are also there, but only the kernel of Raspberry Pi has the drivers of the camera

The previous versions are in the `legacy/<date>-<name>` branches.

## Projects

* [`app`](./app/): the Python application
* [`packages`](./packages/): the packages of the system which Arch Linux ARM doesn't have
* [`system`](./system/): the Arch Linux ARM system which contains the application

Each project has its own `README.md`, `mise.toml`, and `build` and `clean` tasks. To add one:

1. Create its folder with these files
2. Add it to `config_roots` in the root [`mise.toml`](./mise.toml)
3. Add its tasks to the `depends` of the root [`build`](./mise/tasks/build) and [`clean`](./mise/tasks/clean)
4. Add it to the list above

## Getting started

[mise](https://mise.jdx.dev/) (2026.12 or later) installs most of the tools. Building the system also needs an Arch Linux host with [some packages](./system/README.md#requirements), but not `root`.

```bash
mise trust           # Only needed once
mise //:build        # The first time, it also downloads the packages
mise //system:start  # Boots the system in QEMU (Ctrl-A X to quit)
```

## Tasks

The tasks can be called from any folder:

| Task | Description |
| --- | --- |
| `mise //:build` | Build all the projects |
| `mise //:check` | Check the scripts and the Python code of the system, and run the fast tests of its builder |
| `mise //:clean` | Remove what has been built |
| `mise //app:build` | Only build the application |
| `mise //packages:build` | Only build the packages |
| `mise //system:build` | Only build the system, and the packages it needs |
| `mise //system:build --cache=no` | Same, but download everything again (it also works with `//:build`) |
| `mise //system:write-settings` | Change the settings of the system which is already built |
| `mise //system:start` | Boot the system in QEMU |

`mise tasks --all` lists all of them. Inside a project, the short names also work: `mise run build` in `app` is the same as `mise //app:build`.
