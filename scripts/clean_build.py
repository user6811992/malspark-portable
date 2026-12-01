"""Clean build artifacts (dist, build, __pycache__).

Usage:
    python scripts/clean_build.py
    python scripts/clean_build.py --dry-run
    python scripts/clean_build.py --keep-dist
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean build artifacts")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be removed")
    parser.add_argument("--keep-dist", action="store_true", help="Keep dist/ directory")
    args = parser.parse_args()

    targets = [ROOT / "build"]
    if not args.keep_dist:
        targets.append(ROOT / "dist")
    targets.append(ROOT / "__pycache__")

    removed = 0
    for target in targets:
        if target.exists():
            size = sum(f.stat().st_size for f in target.rglob("*") if f.is_file())
            if args.dry_run:
                print(f"  [DRY] {target} ({size // (1024*1024)} MB)")
            else:
                shutil.rmtree(target, ignore_errors=True)
                print(f"  Removed: {target} ({size // (1024*1024)} MB)")
            removed += 1

    # Clean __pycache__ in src and scripts
    for subdir in ("src", "scripts"):
        d = ROOT / subdir
        if d.is_dir():
            for pycache in d.rglob("__pycache__"):
                if args.dry_run:
                    print(f"  [DRY] {pycache}")
                else:
                    shutil.rmtree(pycache, ignore_errors=True)
                    print(f"  Removed: {pycache}")
                removed += 1

    print(f"\n{'Would remove' if args.dry_run else 'Removed'} {removed} items")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
