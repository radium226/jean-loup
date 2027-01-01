from pathlib import Path

from click import command

from radium226.jean_loup.app.common.varlink import serve
from radium226.jean_loup.app.pisugar.connection import connect_to_pisugar
from radium226.jean_loup.app.pisugar.service import SERVICE_NAME, PiSugarService


@command()
def main() -> None:
    """Read the battery, and set the alarm which starts the machine."""
    serve(SERVICE_NAME, Path(__file__).parent, PiSugarService(connect_to_pisugar))
