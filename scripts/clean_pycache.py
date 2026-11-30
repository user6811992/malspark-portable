"""Remove __pycache__ directories and .pyc files.

Usage:
    python scripts/clean_pycache.py
    python scripts/clean_pycache.py --dry-run
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean __pycache__ directories")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be removed")
    parser.add_argument("--path", type=Path, default=Path("."), help="Root path to clean")
    args = parser.parse_args()

    root = args.path.resolve()
    removed = 0
    total_size = 0

    for pycache in root.rglob("__pycache__"):
        size = sum(f.stat().st_size for f in pycache.rglob("*") if f.is_file())
        if args.dry_run:
            print(f"  [DRY] {pycache} ({size // 1024} KB)")
        else:
            shutil.rmtree(pycache, ignore_errors=True)
            print(f"  Removed: {pycache} ({size // 1024} KB)")
        removed += 1
        total_size += size

    # Also remove standalone .pyc files
    for pyc in root.rglob("*.pyc"):
        if pyc.is_file():
            size = pyc.stat().st_size
            if args.dry_run:
                print(f"  [DRY] {pyc} ({size} bytes)")
            else:
                pyc.unlink(missing_ok=True)
                print(f"  Removed: {pyc}")
            removed += 1
            total_size += size

    print(f"\n{'Would remove' if args.dry_run else 'Removed'} {removed} items ({total_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
