"""Clean up temporary files and directories.

Usage:
    python scripts/cleanup_temp.py
    python scripts/cleanup_temp.py --dry-run
    python scripts/cleanup_temp.py --pattern "malspark_preview_*"
"""

from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean up temporary files")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be removed")
    parser.add_argument("--pattern", default="malspark_*", help="Glob pattern for temp dirs")
    parser.add_argument("--temp-dir", type=Path, help="Temp directory (default: system temp)")
    args = parser.parse_args()

    temp = args.temp_dir or Path(tempfile.gettempdir())
    removed = 0
    total_size = 0

    for item in temp.glob(args.pattern):
        if item.is_dir():
            size = sum(f.stat().st_size for f in item.rglob("*") if f.is_file())
            if args.dry_run:
                print(f"  [DRY] {item} ({size // 1024} KB)")
            else:
                shutil.rmtree(item, ignore_errors=True)
                print(f"  Removed: {item} ({size // 1024} KB)")
            removed += 1
            total_size += size
        elif item.is_file():
            size = item.stat().st_size
            if args.dry_run:
                print(f"  [DRY] {item} ({size} bytes)")
            else:
                item.unlink(missing_ok=True)
                print(f"  Removed: {item}")
            removed += 1
            total_size += size

    print(f"\n{'Would remove' if args.dry_run else 'Removed'} {removed} items ({total_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
