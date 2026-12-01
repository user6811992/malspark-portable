"""One-click setup for malspark-portable.

Usage:
    python scripts/setup.py
    python scripts/setup.py --skip-floss
    python scripts/setup.py --skip-gguf-radar

Automates: Python check, uv install, venv creation, dependency sync,
FLOSS install, gguf-radar install, and verification.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str], check: bool = True) -> int:
    print(f"  > {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=ROOT)
    if check and result.returncode != 0:
        print(f"  FAILED (exit {result.returncode})")
    return result.returncode


def check_python() -> bool:
    v = sys.version_info
    print(f"Python: {v.major}.{v.minor}.{v.micro}")
    if v.major < 3 or (v.major == 3 and v.minor < 13):
        print("  ERROR: Python 3.13+ required")
        return False
    print("  OK")
    return True


def check_uv() -> bool:
    if shutil.which("uv"):
        print("uv: found")
        return True
    print("uv: not found. Installing...")
    # Try winget on Windows
    if sys.platform == "win32":
        rc = run(["winget", "install", "astral-sh.uv", "--silent", "--accept-package-agreements", "--accept-source-agreements"], check=False)
        if rc == 0:
            print("  uv installed via winget")
            return True
    print("  Please install uv manually: https://astral.sh/uv/")
    return False


def setup_venv() -> bool:
    venv = ROOT / ".venv"
    if venv.exists():
        print(f"Venv exists: {venv}")
        return True
    print("Creating venv...")
    rc = run([sys.executable, "-m", "venv", str(venv)], check=False)
    if rc != 0:
        # Try uv venv
        rc = run(["uv", "venv", "--python", sys.executable], check=False)
    return rc == 0


def install_deps() -> bool:
    print("Installing dependencies (uv sync)...")
    rc = run(["uv", "sync"], check=False)
    if rc != 0:
        print("  uv sync failed. Try: uv sync --python 3.13")
        return False
    print("  Dependencies installed.")
    return True


def install_floss(skip: bool) -> None:
    if skip:
        print("Skipping FLOSS install.")
        return
    if shutil.which("floss"):
        print("FLOSS: already installed")
        return
    print("Installing FLOSS...")
    if sys.platform == "win32":
        rc = run(["winget", "install", "Mandiant.FLOSS", "--silent", "--accept-package-agreements", "--accept-source-agreements"], check=False)
        if rc == 0:
            print("  FLOSS installed. Set MALSPARK_FLOSS_PATH to the floss.exe path.")
            return
    print("  FLOSS not installed. Install manually: https://github.com/mandiant/flare-floss/releases")


def install_gguf_radar(skip: bool) -> None:
    if skip:
        print("Skipping gguf-radar install.")
        return
    venv_python = ROOT / ".venv" / "Scripts" / "python.exe"
    if not venv_python.is_file():
        venv_python = ROOT / ".venv" / "bin" / "python"
    if not venv_python.is_file():
        print("  Venv python not found; skipping gguf-radar.")
        return
    print("Installing gguf-radar...")
    rc = run(["uv", "pip", "install", "git+https://github.com/Root0ne/gguf-radar"], check=False)
    if rc == 0:
        print("  gguf-radar installed.")
    else:
        print("  gguf-radar install failed. Install manually: uv pip install git+https://github.com/Root0ne/gguf-radar")


def verify() -> bool:
    print("\nVerifying installation...")
    venv_python = ROOT / ".venv" / "Scripts" / "python.exe"
    if not venv_python.is_file():
        venv_python = ROOT / ".venv" / "bin" / "python"
    if not venv_python.is_file():
        print("  ERROR: venv python not found")
        return False

    checks = [
        ([str(venv_python), "-m", "compileall", "-q", "src"], "compileall"),
        ([str(venv_python), "-c", "import malspark; print('import ok')"], "import"),
    ]
    all_ok = True
    for cmd, name in checks:
        rc = subprocess.run(cmd, cwd=ROOT, capture_output=True).returncode
        if rc == 0:
            print(f"  {name}: OK")
        else:
            print(f"  {name}: FAILED")
            all_ok = False
    return all_ok


def main() -> int:
    parser = argparse.ArgumentParser(description="One-click setup for malspark-portable")
    parser.add_argument("--skip-floss", action="store_true", help="Skip FLOSS installation")
    parser.add_argument("--skip-gguf-radar", action="store_true", help="Skip gguf-radar installation")
    args = parser.parse_args()

    print("=== Malspark Portable Setup ===\n")

    if not check_python():
        return 1

    if not check_uv():
        print("\nPlease install uv and re-run this script.")
        return 1

    if not setup_venv():
        print("\nVenv creation failed.")
        return 1

    if not install_deps():
        print("\nDependency installation failed.")
        return 1

    install_floss(args.skip_floss)
    install_gguf_radar(args.skip_gguf_radar)

    if verify():
        print("\n=== Setup complete! ===")
        print("Next steps:")
        print("  1. Copy .env.portable.example to .env and edit")
        print("  2. Start llama-server: llama-server -m model.gguf --port 8080")
        print("  3. Run: uv run malspark doctor")
        print("  4. Run: uv run malspark scan <file> --mock")
        return 0
    else:
        print("\n=== Setup completed with errors. Check above. ===")
        return 1


if __name__ == "__main__":
    sys.exit(main())
