from click.testing import CliRunner

from radium226.jean_loup import app


def test_help() -> None:
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "time-lapses" in result.output
