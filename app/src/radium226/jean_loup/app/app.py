from click import group, version_option


@group()
@version_option(package_name="radium226-jean-loup")
def app() -> None:
    """Take time-lapses of plants with a Raspberry Pi."""
