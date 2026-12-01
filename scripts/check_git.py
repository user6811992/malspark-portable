"""Check git status and recent commits.

Usage:
    python scripts/check_git.py
    python scripts/check_git.py --commits 10
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Check git status")
    parser.add_argument("--commits", type=int, default=5, help="Number of recent commits to show")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent

    # Status
    result = subprocess.run(["git", "status", "--short"], capture_output=True, text=True, cwd=root)
    status = result.stdout.strip()
    if status:
        print("Uncommitted changes:")
        print(status)
    else:
        print("Working tree clean.")

    # Recent commits
    result = subprocess.run(
        ["git", "log", "--oneline", f"-{args.commits}"],
        capture_output=True, text=True, cwd=root,
    )
    print(f"\nRecent commits:")
    for line in result.stdout.strip().splitlines():
        print(f"  {line}")

    # Branch
    result = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True, cwd=root)
    print(f"\nBranch: {result.stdout.strip()}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
