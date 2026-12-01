"""Cross-platform smoke test: verify all Malspark modules import and compile.

Usage:
    python scripts/smoke_test.py
    python scripts/smoke_test.py --platform-check  # also check platform-specific deps
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

# Modules to verify (importable after `pip install -e .` or with PYTHONPATH=src)
MODULES = [
    "malspark.core.config",
    "malspark.core.data_paths",
    "malspark.core.logger",
    "malspark.cli",
    "malspark.app",
]


def check_imports() -> tuple[int, int]:
    passed = 0
    failed = 0
    for mod in MODULES:
        try:
            importlib.import_module(mod)
            print(f"  PASS  import {mod}")
            passed += 1
        except Exception as exc:
            print(f"  FAIL  import {mod}: {exc}")
            failed += 1
    return passed, failed


def check_compile() -> tuple[int, int]:
    import py_compile

    passed = 0
    failed = 0
    src = Path("src")
    if not src.is_dir():
        src = Path(__file__).resolve().parent.parent / "src"
    for py in src.rglob("*.py"):
        try:
            py_compile.compile(str(py), doraise=True)
            passed += 1
        except py_compile.PyCompileError as exc:
            print(f"  FAIL  compile {py}: {exc}")
            failed += 1
    if failed == 0:
        print(f"  PASS  compileall ({passed} files)")
    return passed, failed


def platform_check() -> None:
    print(f"\nPlatform: {sys.platform}")
    print(f"Python: {sys.version}")
    # Check optional deps
    for dep in ("resource", "msvcrt", "signal"):
        try:
            __import__(dep)
            print(f"  OK    {dep} available")
        except ImportError:
            print(f"  WARN  {dep} not available (may be platform-specific)")
    # Check scripts_dir
    try:
        from malspark.core.data_paths import scripts_dir

        sd = scripts_dir()
        print(f"  scripts_dir: {sd} (exists={sd.is_dir()})")
    except Exception as exc:
        print(f"  WARN  scripts_dir check failed: {exc}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Cross-platform smoke test")
    parser.add_argument("--platform-check", action="store_true", help="Check platform-specific deps")
    args = parser.parse_args()

    print("=== Import check ===")
    p1, f1 = check_imports()
    print("\n=== Compile check ===")
    p2, f2 = check_compile()

    if args.platform_check:
        print("\n=== Platform check ===")
        platform_check()

    total_failed = f1 + f2
    print(f"\nResults: {p1 + p2} passed, {total_failed} failed")
    return 1 if total_failed else 0


if __name__ == "__main__":
    sys.exit(main())
