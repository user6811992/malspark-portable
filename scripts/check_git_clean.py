"""Check if the git working tree is clean.

Usage:
    python scripts/check_git_clean.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    result = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=root)
    if result.stdout.strip():
        print("Working tree is NOT clean:")
        print(result.stdout)
        return 1
    print("Working tree is clean.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
