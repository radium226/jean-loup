import pytest

from radium226.jean_loup.system_builder.shell import BuildError, capture, run


def test_capture_returns_the_output() -> None:
    assert capture("cat", stdin="hello") == "hello"


def test_run_adds_environment_variables() -> None:
    run("sh", "-c", 'test "${NAME}" = "value" && test -n "${PATH}"', env={"NAME": "value"})


def test_a_failure_stops_the_build() -> None:
    with pytest.raises(BuildError, match=r"exit code: 3.*sh -c 'exit 3'"):
        run("sh", "-c", "exit 3")


def test_a_missing_program_stops_the_build() -> None:
    with pytest.raises(BuildError, match="missing-program is not installed"):
        run("missing-program")
