"""Resolve paths to the bundled ``data/`` directory.

Works both in a source checkout and in a PyInstaller bundle, where the data
files are extracted under ``sys._MEIPASS``.
"""

from __future__ import annotations

import sys
from pathlib import Path


def data_dir() -> Path:
    """The directory holding Malspark's bundled data files."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "data"
    return Path(__file__).resolve().parents[3] / "data"


def data_file(name: str) -> Path:
    """A single file under the bundled data directory."""
    return data_dir() / name


def scripts_dir() -> Path:
    """The directory holding Malspark's bundled scripts."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "scripts"
    return Path(__file__).resolve().parents[3] / "scripts"


def script_file(name: str) -> Path:
    """A single file under the bundled scripts directory."""
    return scripts_dir() / name


def tools_dir() -> Path:
    """The directory holding bundled external tools (FLOSS, gguf-radar, etc.)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "tools"
    return Path(__file__).resolve().parents[3] / "tools"


def tool_file(name: str) -> Path:
    """A single file under the bundled tools directory."""
    return tools_dir() / name
