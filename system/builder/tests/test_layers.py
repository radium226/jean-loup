from pathlib import Path

from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.rootfs import read_dependency_names
from radium226.jean_loup.system_builder.rootfs.layers import Layer


def test_each_layer_is_above_the_previous_ones() -> None:
    assert Layer.PACKAGES.layers_below == []
    assert Layer.APP.layers_below == [Layer.PACKAGES, Layer.PROVISION]


def test_the_files_of_the_build_are_never_the_ones_of_a_layer(tmp_path: Path) -> None:
    build_folder = BuildFolder(tmp_path)
    layer_folder_paths = {build_folder.layer_folder_path(layer) for layer in Layer}
    assert build_folder.rootfs_mount_folder_path not in layer_folder_paths


def test_the_dependencies_of_the_application_come_from_its_pkgbuild(tmp_path: Path) -> None:
    pkgbuild_file_path = tmp_path / "PKGBUILD"
    pkgbuild_file_path.write_text("depends=(\n    python\n    python-click # A comment\n)\nmakedepends=(gcc)\n")
    assert read_dependency_names(pkgbuild_file_path) == ["python", "python-click"]
