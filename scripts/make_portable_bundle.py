"""Create a one-click portable bundle (zip) of the Malspark portable build.

Usage:
    python scripts/make_portable_bundle.py
    python scripts/make_portable_bundle.py --dist dist/malspark-portable --out malspark-portable.zip

Bundles the PyInstaller onedir output + a launcher .bat/.sh + README snippet
into a single zip that anyone can extract and run.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

LAUNCHER_BAT = """@echo off
REM Malspark Portable Launcher
REM Double-click to start the Malspark CLI.
cd /d "%~dp0"
malspark-portable\\malspark-portable.exe %*
pause
"""

LAUNCHER_SH = """#!/bin/bash
# Malspark Portable Launcher
cd "$(dirname "$0")"
./malspark-portable/malspark-portable "$@"
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Create portable bundle")
    parser.add_argument("--dist", type=Path, default=Path("dist/malspark-portable"), help="PyInstaller onedir output")
    parser.add_argument("--out", type=Path, default=Path("malspark-portable-bundle.zip"), help="Output zip path")
    args = parser.parse_args()

    if not args.dist.is_dir():
        print(f"Dist directory not found: {args.dist}", file=sys.stderr)
        print("Run: python scripts/build_portable.py --onedir", file=sys.stderr)
        return 1

    # Create a staging directory
    stage = Path("dist/_bundle_stage")
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    # Copy the onedir bundle
    shutil.copytree(args.dist, stage / "malspark-portable")

    # Add launcher scripts
    (stage / "run.bat").write_text(LAUNCHER_BAT, encoding="utf-8")
    (stage / "run.sh").write_text(LAUNCHER_SH, encoding="utf-8")

    # Add a quick README
    (stage / "README.txt").write_text(
        "Malspark Portable Bundle\n"
        "========================\n\n"
        "1. Extract this zip to any folder.\n"
        "2. (Optional) Install FLOSS: winget install Mandiant.FLOSS\n"
        "3. (Optional) Install gguf-radar: pip install git+https://github.com/Root0ne/gguf-radar\n"
        "4. Double-click run.bat (Windows) or run ./run.sh (Linux/macOS).\n"
        "5. Use: malspark-portable.exe scan <file> --mock\n\n"
        "For LLM analysis, start llama-server first:\n"
        "  llama-server -m model.gguf --port 8080 -ngl 0 -c 4096\n"
        "  malspark-portable.exe scan sample.exe --output out.json\n\n"
        "See PORTABLE.md in the source repo for full setup.\n",
        encoding="utf-8",
    )

    # Create zip
    shutil.make_archive(str(args.out).replace(".zip", ""), "zip", stage)
    # make_archive adds .zip automatically; rename if needed
    produced = Path(str(args.out).replace(".zip", "") + ".zip")
    if produced != args.out and produced.exists():
        produced.rename(args.out)

    # Clean up stage
    shutil.rmtree(stage)

    print(f"Bundle created: {args.out}")
    print(f"Size: {args.out.stat().st_size / (1024**2):.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
