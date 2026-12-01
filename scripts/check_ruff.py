"""Run ruff checks on the codebase.

Usage:
    python scripts/check_ruff.py
    python scripts/check_ruff.py --fix
    python scripts/check_ruff.py --path src
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ruff checks")
    parser.add_argument("--fix", action="store_true", help="Auto-fix issues")
    parser.add_argument("--path", type=Path, default=Path("src"), help="Path to check")
    args = parser.parse_args()

    cmd = [sys.executable, "-m", "ruff", "check", str(args.path)]
    if args.fix:
        cmd.append("--fix")

    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        print("\nRuff found issues. Run with --fix to auto-fix.")
    else:
        print("\nRuff: all checks passed.")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
