from pathlib import Path

from radium226.jean_loup.app.common.varlink import serve
from radium226.jean_loup.app.pisugar.connection import connect_to_pisugar
from radium226.jean_loup.app.pisugar.service import SERVICE_NAME, PiSugarService

serve(SERVICE_NAME, Path(__file__).parent, PiSugarService(connect_to_pisugar))
