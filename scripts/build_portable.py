"""Build a portable Malspark bundle (one-file and onedir) with PyInstaller.

Usage:
    python scripts/build_portable.py              # both onedir + onefile
    python scripts/build_portable.py --onedir     # directory bundle only
    python scripts/build_portable.py --onefile    # single exe only
    python scripts/build_portable.py --clean      # remove previous builds first

Requires: pyinstaller (uv pip install pyinstaller)
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"


def run(cmd: list[str]) -> int:
    print(">", " ".join(cmd))
    return subprocess.run(cmd, cwd=ROOT).returncode


def clean() -> None:
    for d in (DIST, BUILD):
        if d.exists():
            shutil.rmtree(d)
            print(f"removed {d}")


def build_onefile() -> int:
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile", "--name", "malspark-portable",
        "--add-data", "data;data",
        "--add-data", "scripts;scripts",
        "--add-data", "tools;tools",
        "--add-data", "src/malspark/agents/prompts;malspark/agents/prompts",
        "--collect-all", "rfc3987_syntax",
        "--collect-submodules", "malspark",
        "src/malspark/cli.py",
        "-y",
    ]
    return run(cmd)
 
 
def build_onedir() -> int:
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onedir", "--name", "malspark-portable",
        "--add-data", "data;data",
        "--add-data", "scripts;scripts",
        "--add-data", "tools;tools",
        "--add-data", "src/malspark/agents/prompts;malspark/agents/prompts",
        "--collect-all", "rfc3987_syntax",
        "--collect-submodules", "malspark",
        "src/malspark/cli.py",
        "-y",
    ]
    return run(cmd)
 
 
def main() -> int:
    parser = argparse.ArgumentParser(description="Build portable Malspark bundle")
    parser.add_argument("--onedir", action="store_true", help="Build directory bundle only")
    parser.add_argument("--onefile", action="store_true", help="Build single exe only")
    parser.add_argument("--clean", action="store_true", help="Remove previous builds first")
    args = parser.parse_args()

    if args.clean:
        clean()

    both = not args.onedir and not args.onefile
    rc = 0
    if args.onedir or both:
        rc = build_onedir() or rc
    if args.onefile or both:
        rc = build_onefile() or rc

    if rc == 0:
        print("\nBuild complete. Artifacts in:", DIST)
    else:
        print("\nBuild failed.")
    return rc


if __name__ == "__main__":
    sys.exit(main())
