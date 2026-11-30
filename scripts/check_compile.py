"""Run compileall on the codebase.

Usage:
    python scripts/check_compile.py
    python scripts/check_compile.py --path src scripts
"""

from __future__ import annotations

import argparse
import py_compile
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Run compileall")
    parser.add_argument("--path", nargs="*", default=["src", "scripts"], help="Paths to compile")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    failed = 0
    for p in args.path:
        target = root / p
        if not target.exists():
            print(f"  SKIP  {p} (not found)")
            continue
        if target.is_file():
            try:
                py_compile.compile(str(target), doraise=True)
                print(f"  OK    {p}")
            except py_compile.PyCompileError as exc:
                print(f"  FAIL  {p}: {exc}")
                failed += 1
        else:
            for py in target.rglob("*.py"):
                try:
                    py_compile.compile(str(py), doraise=True)
                except py_compile.PyCompileError as exc:
                    print(f"  FAIL  {py}: {exc}")
                    failed += 1
            print(f"  OK    {p} ({sum(1 for _ in target.rglob('*.py'))} files)")

    if failed:
        print(f"\n{failed} file(s) failed to compile.")
        return 1
    print("\nCompile: all passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
