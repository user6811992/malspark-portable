"""Compare two directories (file listing, sizes, checksums).

Usage:
    python scripts/diff_dirs.py dir_a dir_b
    python scripts/diff_dirs.py dir_a dir_b --checksums
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two directories")
    parser.add_argument("dir_a", type=Path)
    parser.add_argument("dir_b", type=Path)
    parser.add_argument("--checksums", action="store_true", help="Compare file checksums")
    args = parser.parse_args()

    if not args.dir_a.is_dir() or not args.dir_b.is_dir():
        print("Both must be directories.", file=__import__("sys").stderr)
        return 2

    files_a = {str(p.relative_to(args.dir_a)): p for p in args.dir_a.rglob("*") if p.is_file()}
    files_b = {str(p.relative_to(args.dir_b)): p for p in args.dir_b.rglob("*") if p.is_file()}

    only_a = set(files_a) - set(files_b)
    only_b = set(files_b) - set(files_a)
    common = set(files_a) & set(files_b)

    print(f"Files only in A: {len(only_a)}")
    for f in sorted(only_a)[:10]:
        print(f"  + {f}")
    print(f"\nFiles only in B: {len(only_b)}")
    for f in sorted(only_b)[:10]:
        print(f"  + {f}")

    if args.checksums:
        diffs = 0
        for f in sorted(common):
            if sha256_file(files_a[f]) != sha256_file(files_b[f]):
                print(f"  DIFF: {f}")
                diffs += 1
        print(f"\nCommon files: {len(common)}, differing: {diffs}")
    else:
        print(f"\nCommon files: {len(common)}")

    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
