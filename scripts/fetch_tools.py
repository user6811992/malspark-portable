"""Fetch external tools (FLOSS, gguf-radar) for offline bundling.

Usage:
    python scripts/fetch_tools.py                # download to tools/
    python scripts/fetch_tools.py --check         # verify installed tools

Downloads FLOSS and gguf-radar binaries into a local tools/ directory so the
portable bundle can be fully offline. Requires network access.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = ROOT / "tools"


def check_tool(name: str, env_var: str) -> str | None:
    env = os.environ.get(env_var)
    if env and Path(env).is_file():
        return env
    return shutil.which(name)


def check_all() -> int:
    tools = [
        ("gguf-radar", "GGUF_RADAR_PATH"),
        ("modelscan", "MODELSCAN_PATH"),
        ("floss", "MALSPARK_FLOSS_PATH"),
    ]
    missing = 0
    for name, env in tools:
        path = check_tool(name, env)
        if path:
            print(f"  OK    {name}: {path}")
        else:
            print(f"  MISS  {name} (set {env})")
            missing += 1
    return 1 if missing else 0


def fetch_gguf_radar() -> int:
    print("Installing gguf-radar via pip...")
    return subprocess.run(
        [sys.executable, "-m", "pip", "install", "gguf-radar"],
        cwd=ROOT,
    ).returncode


def fetch_modelscan() -> int:
    print("Installing modelscan via pip...")
    return subprocess.run(
        [sys.executable, "-m", "pip", "install", "modelscan"],
        cwd=ROOT,
    ).returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch external tools for offline bundling")
    parser.add_argument("--check", action="store_true", help="Check installed tools only")
    args = parser.parse_args()

    if args.check:
        return check_all()

    TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    rc = 0
    rc = fetch_gguf_radar() or rc
    rc = fetch_modelscan() or rc

    # Copy found binaries to tools/
    for name, env in [("gguf-radar", "GGUF_RADAR_PATH"), ("modelscan", "MODELSCAN_PATH")]:
        path = check_tool(name, env)
        if path:
            dst = TOOLS_DIR / Path(path).name
            shutil.copy2(path, dst)
            print(f"  Copied {name} -> {dst}")

    print(f"\nTools directory: {TOOLS_DIR}")
    check_all()
    return rc


if __name__ == "__main__":
    sys.exit(main())
