"""Find large files in a directory.

Usage:
    python scripts/find_large_files.py
    python scripts/find_large_files.py --path D:\\AiModels --min-size 100
"""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Find large files")
    parser.add_argument("--path", type=Path, default=Path("."), help="Root path")
    parser.add_argument("--min-size", type=int, default=50, help="Minimum size in MB")
    parser.add_argument("--top", type=int, default=20, help="Show top N files")
    args = parser.parse_args()

    min_bytes = args.min_size * 1024 * 1024
    files = []
    for p in args.path.rglob("*"):
        if p.is_file():
            try:
                sz = p.stat().st_size
                if sz >= min_bytes:
                    files.append((sz, p))
            except OSError:
                pass

    files.sort(reverse=True)
    print(f"Files >= {args.min_size} MB in {args.path}:")
    for sz, p in files[: args.top]:
        print(f"  {sz // (1024*1024):6d} MB  {p}")
    print(f"\nTotal: {len(files)} files, {sum(s for s, _ in files) // (1024*1024)} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
