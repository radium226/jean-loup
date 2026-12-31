"""The layers of the root filesystem.

Each one only contains what is different from the ones below, so a change in the highest one is fast to build.
"""

from collections.abc import Generator, Sequence
from contextlib import ExitStack, contextmanager
from enum import StrEnum
from pathlib import Path

from radium226.jean_loup.system_builder.build_folder import BuildFolder
from radium226.jean_loup.system_builder.locks import exclusive_lock, shared_lock
from radium226.jean_loup.system_builder.mounts import overlay_mounted, read_only_overlay_mounted
from radium226.jean_loup.system_builder.shell import run


class Layer(StrEnum):
    """From the lowest to the highest."""

    PACKAGES = "packages"
    PROVISION = "provision"
    APP = "app"

    @property
    def layers_below(self) -> "list[Layer]":
        layers = list(Layer)
        return layers[: layers.index(self)]


@contextmanager
def new_layer(build_folder: BuildFolder, layer: Layer) -> Generator[Path]:
    """Build a layer from nothing, and give the folder which shows it with the ones below.

    What is changed in this folder is only written in the new layer. It's ready when the block ends without any error.
    """
    with (
        _shared_locks(build_folder, layer.layers_below),
        exclusive_lock(build_folder.layer_lock_file_path(layer)),
    ):
        ready_file_path = build_folder.layer_ready_file_path(layer)
        ready_file_path.unlink(missing_ok=True)
        layer_folder_path = _create_empty_folder(build_folder.layer_folder_path(layer))

        if layer.layers_below:
            overlay_folder_path = _create_empty_folder(build_folder.layer_overlay_folder_path(layer))
            with overlay_mounted(
                _from_the_highest(build_folder, layer.layers_below),
                layer_folder_path,
                overlay_folder_path,
                _create_mount_folder(build_folder),
            ):
                yield build_folder.rootfs_mount_folder_path
        else:
            yield layer_folder_path

        build_folder.mark_as_ready(ready_file_path)


@contextmanager
def mounted_rootfs(build_folder: BuildFolder) -> Generator[Path]:
    """Give the folder which shows all the layers. Nothing can be changed there."""
    layers = list(Layer)
    with (
        _shared_locks(build_folder, layers),
        read_only_overlay_mounted(_from_the_highest(build_folder, layers), _create_mount_folder(build_folder)),
    ):
        yield build_folder.rootfs_mount_folder_path


@contextmanager
def _shared_locks(build_folder: BuildFolder, layers: Sequence[Layer]) -> Generator[None]:
    with ExitStack() as locks:
        for layer in layers:
            locks.enter_context(shared_lock(build_folder.layer_lock_file_path(layer)))
        yield


def _from_the_highest(build_folder: BuildFolder, layers: Sequence[Layer]) -> list[Path]:
    return [build_folder.layer_folder_path(layer) for layer in reversed(layers)]


def _create_empty_folder(folder_path: Path) -> Path:
    run("rm", "-rf", "--one-file-system", folder_path)
    folder_path.mkdir(parents=True)
    return folder_path


def _create_mount_folder(build_folder: BuildFolder) -> Path:
    """Several builds can use the same one: what they mount is only visible in their own namespace."""
    build_folder.rootfs_mount_folder_path.mkdir(parents=True, exist_ok=True)
    return build_folder.rootfs_mount_folder_path
