"""Check that required paths and files exist.

Usage:
    python scripts/check_paths.py
    python scripts/check_paths.py --paths src data scripts
"""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Check paths")
    parser.add_argument("--paths", nargs="*", default=["src", "data", "scripts", "docs", "tests"], help="Paths to check")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    ok = True
    for p in args.paths:
        target = root / p
        if target.exists():
            kind = "dir" if target.is_dir() else "file"
            count = len(list(target.rglob("*"))) if target.is_dir() else 1
            print(f"  OK    {p:20s} ({kind}, {count} entries)")
        else:
            print(f"  MISSING {p}")
            ok = False

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
