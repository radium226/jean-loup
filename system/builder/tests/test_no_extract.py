from radium226.jean_loup.system_builder.arch_linux.pacman import CONFIG_FILE_PATH, OPTIONS_FILE_PATH
from radium226.jean_loup.system_builder.rootfs.no_extract import NO_EXTRACT_OPTION


def test_pacman_reads_the_options_of_the_system() -> None:
    general_options, *_ = CONFIG_FILE_PATH.read_text().split("[jean-loup]")
    assert f"Include = {OPTIONS_FILE_PATH}\n" in general_options


def test_the_exceptions_come_after_what_they_change() -> None:
    patterns = NO_EXTRACT_OPTION.removeprefix("NoExtract = ").split()
    assert patterns.index("usr/share/locale/*") < patterns.index("!usr/share/locale/locale.alias")
