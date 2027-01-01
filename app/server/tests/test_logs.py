import logging

from radium226.jean_loup.app.common.logs import JournalFormatter


def test_systemd_knows_the_level_of_each_line() -> None:
    def format_record(level: int, message: str, error: Exception | None = None) -> str:
        error_info = (type(error), error, error.__traceback__) if error else None
        return JournalFormatter().format(logging.LogRecord("name", level, __file__, 1, message, None, error_info))

    assert format_record(logging.INFO, "on") == "<6>on"
    assert format_record(logging.WARNING, "off") == "<4>off"
    assert format_record(logging.CRITICAL, "broken") == "<3>broken"
    # Including all the lines of the details of an error
    lines = format_record(logging.ERROR, "failed", ValueError("details")).splitlines()
    assert len(lines) > 1
    assert all(line.startswith("<3>") for line in lines)
