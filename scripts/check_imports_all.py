"""Check that all Python files can be parsed (syntax check).

Usage:
    python scripts/check_imports_all.py
    python scripts/check_imports_all.py --path src
"""

from __future__ import annotations

import argparse
import ast
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Python syntax")
    parser.add_argument("--path", type=Path, default=Path("src"), help="Path to check")
    args = parser.parse_args()

    root = args.path
    if not root.exists():
        print(f"Path not found: {root}", file=__import__("sys").stderr)
        return 2

    failed = 0
    checked = 0
    for py in root.rglob("*.py"):
        checked += 1
        try:
            ast.parse(py.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            print(f"  FAIL  {py}: {exc}")
            failed += 1

    if failed:
        print(f"\n{failed}/{checked} file(s) have syntax errors.")
        return 1
    print(f"All {checked} files have valid syntax.")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
