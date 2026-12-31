"""What makepkg says about a PKGBUILD, in the format of the .SRCINFO files."""

from collections import defaultdict
from dataclasses import dataclass
from pathlib import PurePosixPath

from radium226.jean_loup.system_builder.download_cache import SourceArchive

DEPENDENCY_KEYS = ("depends", "makedepends", "checkdepends")


@dataclass(frozen=True)
class Source:
    """A file which makepkg would download by itself, if it was not already there."""

    file_name: str
    archive: SourceArchive


@dataclass(frozen=True)
class Recipe:
    dependency_names: list[str]
    sources: list[Source]


def parse_recipe(srcinfo: str) -> Recipe:
    values = defaultdict(list)
    for line in srcinfo.splitlines():
        key, separator, value = line.strip().partition(" = ")
        if key == "pkgname":
            break  # What follows is only about one of the packages, and not needed to build them
        if separator:
            values[key].append(value)

    package_name = values["pkgbase"][0]
    return Recipe(
        dependency_names=[name for key in DEPENDENCY_KEYS for name in values[key]],
        sources=[
            _parse_source(package_name, source, sha256)
            for source, sha256 in zip(values["source"], values["sha256sums"], strict=True)
            if "://" in source  # The other ones are next to the PKGBUILD
        ],
    )


def _parse_source(package_name: str, source: str, sha256: str) -> Source:
    """Parse a source, which can start with the name of its file: name::url."""
    file_name, separator, url = source.rpartition("::")
    return Source(
        file_name=file_name if separator else PurePosixPath(url).name,
        archive=SourceArchive(package_name, url, sha256),
    )
