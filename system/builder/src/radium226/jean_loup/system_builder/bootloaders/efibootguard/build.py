import shutil
from pathlib import Path

from radium226.jean_loup.system_builder.bootloaders.cross_compilation import ARM_PLATFORM, make
from radium226.jean_loup.system_builder.bootloaders.efibootguard.gnu_efi import install_gnu_efi
from radium226.jean_loup.system_builder.bootloaders.efibootguard.slot_config import write_slot_config
from radium226.jean_loup.system_builder.build_folder import BuildFolder, Step
from radium226.jean_loup.system_builder.download_cache import DownloadCache, SourceArchive
from radium226.jean_loup.system_builder.locks import exclusive_lock
from radium226.jean_loup.system_builder.shell import BuildError, log, run
from radium226.jean_loup.system_builder.slots import SLOTS

VERSION = "0.22"
SOURCE = SourceArchive(
    name="efibootguard",
    url=f"https://github.com/siemens/efibootguard/archive/refs/tags/v{VERSION}.tar.gz",
    sha256="6c68c541311dcc8c2be0042f7887acc2a24d2ac68a88d426380fdbda9f476ae8",
)

COMMON_CONFIGURE_ARGUMENTS = ("--disable-tests", "--disable-completion")


def build_efibootguard(build_folder: BuildFolder, download_cache: DownloadCache) -> None:
    with exclusive_lock(build_folder.lock_file_path(Step.EFIBOOTGUARD)):
        log("Building EFI Boot Guard...")
        folder_path = build_folder.efibootguard_folder_path
        shutil.rmtree(folder_path, ignore_errors=True)

        sysroot_folder_path = folder_path / "sysroot"
        install_gnu_efi(download_cache, folder_path / "gnu-efi", sysroot_folder_path)
        # Only constants, which are the same for all the architectures
        (sysroot_folder_path / "usr/include/pci").symlink_to("/usr/include/pci")

        source_folder_path = folder_path / "source"
        download_cache.extract_source(SOURCE, source_folder_path)
        _generate_configure(source_folder_path)

        # Each variant is compiled in its own folder, next to the source
        bootloader_file_path = _compile_bootloader(folder_path / "bootloader-arm", sysroot_folder_path)
        bg_setenv_for_arm_file_path = _compile_bg_setenv(folder_path / "tools-arm", f"--host={ARM_PLATFORM}")
        bg_setenv_for_host_file_path = _compile_bg_setenv(folder_path / "tools-host")

        build_folder.efibootguard_file_path.parent.mkdir()
        shutil.copy(bootloader_file_path, build_folder.efibootguard_file_path)
        shutil.copy(bg_setenv_for_arm_file_path, build_folder.bg_setenv_file_path)
        for slot in SLOTS:
            write_slot_config(slot, bg_setenv_for_host_file_path, build_folder.slot_config_folder_path(slot))


def _generate_configure(source_folder_path: Path) -> None:
    run("autoreconf", "-fi", cwd=source_folder_path)
    # The macros of autoconf-archive are left as they are when it's missing, without any error
    configure_lines = (source_folder_path / "configure").read_text().splitlines()
    if any(line.lstrip(" ").startswith("AX_") for line in configure_lines):
        raise BuildError("autoconf-archive is not installed!")


def _compile_bootloader(folder_path: Path, sysroot_folder_path: Path) -> Path:
    folder_path.mkdir()
    run(
        "../source/configure",
        f"--host={ARM_PLATFORM}",
        f"--with-gnuefi-sys-dir={sysroot_folder_path}",
        f"--with-gnuefi-lib-dir={sysroot_folder_path / 'usr/lib'}",
        *COMMON_CONFIGURE_ARGUMENTS,
        cwd=folder_path,
        env={
            # Only the header of libpci is needed, and pkg-config must not find the x86 library of the host
            "LIBPCI_CFLAGS": " ",
            "LIBPCI_LIBS": " ",
            "PKG_CONFIG_LIBDIR": str(sysroot_folder_path / "usr/lib/pkgconfig"),
        },
    )
    make("efibootguardaa64.efi", folder_path=folder_path)
    return folder_path / "efibootguardaa64.efi"


def _compile_bg_setenv(folder_path: Path, *configure_arguments: str) -> Path:
    """Compile the tool which configures the slots: during the build on the host, and in the system to upgrade it."""
    folder_path.mkdir()
    run(
        "../source/configure",
        "--disable-bootloader",
        *COMMON_CONFIGURE_ARGUMENTS,
        *configure_arguments,
        cwd=folder_path,
    )
    # Static, because the libraries of the cross-compiler are not the ones of the system
    make("LDFLAGS=-all-static -s", "bg_setenv", folder_path=folder_path)
    return folder_path / "bg_setenv"
