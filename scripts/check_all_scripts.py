"""Check that all scripts compile.

Usage:
    python scripts/check_all_scripts.py
"""

from __future__ import annotations

import py_compile
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parent
    scripts = sorted(root.rglob("*.py"))
    failed = 0
    for s in scripts:
        try:
            py_compile.compile(str(s), doraise=True)
        except py_compile.PyCompileError as exc:
            print(f"  FAIL  {s.relative_to(root.parent)}: {exc}")
            failed += 1
    if failed:
        print(f"\n{failed} script(s) failed to compile.")
        return 1
    print(f"All {len(scripts)} scripts compile successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
