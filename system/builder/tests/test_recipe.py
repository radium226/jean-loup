from radium226.jean_loup.system_builder.packages.recipe import parse_recipe

SHA256 = "a" * 64

SRCINFO = f"""\
pkgbase = camera
\tpkgver = 1.0
\tmakedepends = meson
\tdepends = libcamera.so
\tsource = https://example.com/camera-1.0.tar.xz
\tsource = camera.tar.gz::https://example.com/v1.0.tar.gz
\tsource = fix.patch
\tsha256sums = {SHA256}
\tsha256sums = {SHA256}
\tsha256sums = {SHA256}

pkgname = camera

pkgname = camera-tools
\tdepends = camera=1.0
"""


def test_the_packages_are_not_dependencies_of_themselves() -> None:
    assert parse_recipe(SRCINFO).dependency_names == ["libcamera.so", "meson"]


def test_only_the_remote_sources_are_downloaded() -> None:
    sources = parse_recipe(SRCINFO).sources
    assert [source.file_name for source in sources] == ["camera-1.0.tar.xz", "camera.tar.gz"]
    assert {source.archive.sha256 for source in sources} == {SHA256}


def test_the_version_is_part_of_the_name_in_the_cache() -> None:
    archive = parse_recipe(SRCINFO).sources[0].archive
    assert archive.file_name == f"camera-{SHA256[:12]}.tar.xz"
