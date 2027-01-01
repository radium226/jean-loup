import os
from pathlib import Path

from radium226.jean_loup.system_builder.locks import shared_lock
from radium226.jean_loup.system_builder.sd_card.device import Device
from radium226.jean_loup.system_builder.shell import BuildError, log, run


def check_device(device: Device, image_size: int) -> None:
    """Refuse everything which doesn't look like an SD card which is not used."""
    if not device.is_disk:
        raise BuildError(f"{device.path} is not a whole disk!")
    if not device.is_removable:
        raise BuildError(f"{device.path} can't be removed from this computer, so it's not an SD card!")
    if device.mount_points:
        raise BuildError(f"{device.path} is used, unmount it first: {', '.join(device.mount_points)}")
    if device.size < image_size:
        raise BuildError(f"{device.path} is too small, or there is no card inside!")


def write_image(image_file_path: Path, device: Device) -> None:
    """Write the image, then read it again to compare. sudo is only used when the disk can't be written without it."""
    sudo = () if os.access(device.path, os.R_OK | os.W_OK) else ("sudo",)
    # Nobody changes the image in the meantime
    with shared_lock(image_file_path):
        log(f"Writing {device.path}...")
        # Without the cache of the kernel, so that what is compared really comes from the card
        run(*sudo, "dd", f"if={image_file_path}", f"of={device.path}", *("bs=4M", "oflag=direct", "status=progress"))
        # Forget what the kernel has read before. Unlike blockdev --flushbufs, this doesn't need to be root
        run(*sudo, "dd", f"if={device.path}", "iflag=nocache", "count=0", "status=none")

        log("Reading it again to compare...")
        run(*sudo, "cmp", f"--bytes={image_file_path.stat().st_size}", image_file_path, device.path)
    log(f"The SD card is ready: {device.path}")
