"""The files of the packages which are never installed, because nothing uses them on the machine.

The machine has the same patterns in its own pacman.conf. Otherwise, the upgrades would install these files again.
"""

NO_EXTRACT_PATTERNS = (
    # To compile programs. The packages are built in another system, which has them.
    "usr/include/*",
    "usr/lib/*.a",
    "usr/share/gir-1.0/*",
    # The documentation
    "usr/share/doc/*",
    "usr/share/info/*",
    "usr/share/man/*",
    # The translations, except the names of the locales
    "usr/share/locale/*",
    "!usr/share/locale/locale.alias",
)

# As a line of pacman.conf
NO_EXTRACT_OPTION = f"NoExtract = {' '.join(NO_EXTRACT_PATTERNS)}"
