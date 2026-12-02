"""PravaahForge - the sewer program: gravity sewer networks to CPHEEO rules (see BLUEPRINT.md).

The sewer and water programs share no code (user decision): this package has everything it uses.
"""
import os
import sys

PKG = os.path.dirname(os.path.abspath(__file__))      # the package's folder: rules/, decisions/, static/
ROOT = os.path.dirname(PKG)                            # the repository (read only when packed)
DATA_DIR = os.path.join(PKG, "rules")                  # the rules files (criteria, pipe catalog ...)


def _documents():
    """The user's Documents folder (where Windows has it, also when moved to OneDrive)."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:      # CSIDL_PERSONAL
            return buf.value
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def _home():
    """The sewer program's data folder (its projects/ and output/): REBORN_SEWER_HOME when set (the desktop app:
    <master folder>/Sewer); packed without it: Documents/PravaahForge/Sewer; else home/sewer of the repository."""
    if os.environ.get("REBORN_SEWER_HOME"):
        return os.environ["REBORN_SEWER_HOME"]
    if getattr(sys, "frozen", False):
        return os.path.join(_documents(), "PravaahForge", "Sewer")
    return os.path.join(ROOT, "home", "sewer")


HOME = _home()


class DesignError(Exception):
    """An input or network problem that stops a run."""
