"""Count lines of code in the project.

Usage:
    python scripts/count_lines.py
    python scripts/count_lines.py --path src
"""

from __future__ import annotations

import argparse
from pathlib import Path


def count_lines(path: Path, extensions: set[str]) -> tuple[int, int]:
    files = 0
    lines = 0
    for p in path.rglob("*"):
        if p.is_file() and p.suffix in extensions:
            files += 1
            try:
                lines += sum(1 for _ in open(p, encoding="utf-8", errors="replace"))
            except OSError:
                pass
    return files, lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Count lines of code")
    parser.add_argument("--path", type=Path, default=Path("."), help="Root path")
    parser.add_argument("--ext", nargs="*", default=[".py"], help="File extensions")
    args = parser.parse_args()

    exts = set(args.ext)
    files, lines = count_lines(args.path, exts)
    print(f"Files: {files}")
    print(f"Lines: {lines}")
    print(f"Avg lines/file: {lines // files if files else 0}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
