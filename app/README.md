# App

The Python application. For now, it only has a `jean-loup` command which does nothing.

It's installed in the [system](../system/) as an Arch Linux package: see its [`PKGBUILD`](../packages/jean-loup/PKGBUILD), which also lists its dependencies.

```bash
mise run build # Creates the wheel and the sdist in dist/
mise run clean # Removes dist/

mise x -- uv run jean-loup --help
mise x -- uv run pytest
```

The code is in [`src/radium226/jean_loup/app`](./src/radium226/jean_loup/app/), and the tests are in [`tests`](./tests/).
