"""Find duplicate files by size and checksum.

Usage:
    python scripts/find_duplicates.py D:\\AiModels
    python scripts/find_duplicates.py . --min-size 1
"""

from __future__ import annotations

import argparse
import hashlib
from collections import defaultdict
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Find duplicate files")
    parser.add_argument("directory", type=Path, help="Directory to scan")
    parser.add_argument("--min-size", type=int, default=1, help="Minimum size in MB")
    args = parser.parse_args()

    if not args.directory.is_dir():
        print(f"Not a directory: {args.directory}", file=__import__("sys").stderr)
        return 2

    min_bytes = args.min_size * 1024 * 1024
    by_size = defaultdict(list)
    for p in args.directory.rglob("*"):
        if p.is_file():
            try:
                sz = p.stat().st_size
                if sz >= min_bytes:
                    by_size[sz].append(p)
            except OSError:
                pass

    # Only check sizes with multiple files
    dup_groups = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash = defaultdict(list)
        for p in paths:
            by_hash[sha256_file(p)].append(p)
        for h, ps in by_hash.items():
            if len(ps) > 1:
                dup_groups.append((size, h, ps))

    if not dup_groups:
        print("No duplicates found.")
        return 0

    total_wasted = 0
    for size, h, ps in dup_groups:
        wasted = size * (len(ps) - 1)
        total_wasted += wasted
        print(f"\nDuplicate ({size // (1024*1024)} MB each, {len(ps)} copies):")
        for p in ps:
            print(f"  {p}")
        print(f"  Wasted: {wasted // (1024*1024)} MB")

    print(f"\nTotal duplicate groups: {len(dup_groups)}")
    print(f"Total wasted space: {total_wasted // (1024*1024)} MB")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
