"""Trim trailing whitespace from source files.

Usage:
    python scripts/trim_whitespace.py
    python scripts/trim_whitespace.py --dry-run
    python scripts/trim_whitespace.py --path src
"""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Trim trailing whitespace")
    parser.add_argument("--path", type=Path, default=Path("."), help="Root path")
    parser.add_argument("--dry-run", action="store_true", help="Show what would change")
    parser.add_argument("--ext", nargs="*", default=[".py", ".md", ".yaml", ".yml", ".toml"], help="Extensions")
    args = parser.parse_args()

    exts = set(args.ext)
    changed = 0
    for p in args.path.rglob("*"):
        if p.is_file() and p.suffix in exts:
            try:
                text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            lines = text.splitlines(keepends=True)
            new_lines = [line.rstrip() + ("\n" if line.endswith("\n") else "") for line in lines]
            # Preserve final newline state
            new_text = "".join(new_lines)
            if new_text != text:
                if args.dry_run:
                    print(f"  [DRY] {p}")
                else:
                    p.write_text(new_text, encoding="utf-8")
                    print(f"  Trimmed: {p}")
                changed += 1

    print(f"\n{'Would trim' if args.dry_run else 'Trimmed'} {changed} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
