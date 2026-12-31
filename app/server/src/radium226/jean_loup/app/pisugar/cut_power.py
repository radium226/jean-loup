"""Asks the PiSugar to cut the power. systemd runs it at the very end, when nothing is written anymore."""

import sys

from radium226.jean_loup.app.pisugar.connection import connect_to_pisugar

DELAY = 10  # In seconds: what the kernel still needs to stop


def main() -> None:
    try:
        with connect_to_pisugar() as pisugar:
            pisugar.cut_power(DELAY)
    except OSError as error:
        print(f"The PiSugar doesn't respond: {error}", file=sys.stderr)  # noqa: T201


if __name__ == "__main__":
    main()
