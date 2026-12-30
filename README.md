# Jean-Loup

> [!IMPORTANT]
> If you're watching this page from [the repo in GitHub](https://github.com/radium226/jean-loup), please note it's only a read-only mirror from [the repo in SourceHut](https://git.sr.ht/~radium226/jean-loup).
> You can follow the tickets in [this tracker](https://todo.sr.ht/~radium226/jean-loup).

## Development

The project uses [mise](https://mise.jdx.dev/). Each subproject has its own `mise.toml` and tasks:

* [`app`](./app/) contains the Python application
* [`system`](./system/) contains everything to build the Arch Linux ARM system that will contain the application

```bash
mise trust --all  # Only needed once
mise run check # Run shellcheck on the tasks
mise run build
mise run clean
```
