"""Check that all Malspark modules can be imported.

Usage:
    python scripts/check_imports.py
    python scripts/check_imports.py --path src
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Check module imports")
    parser.add_argument("--path", type=Path, default=Path("src"), help="Source root")
    args = parser.parse_args()

    src = args.path.resolve()
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))

    modules = [
        "malspark.core.config",
        "malspark.core.data_paths",
        "malspark.core.logger",
        "malspark.cli",
        "malspark.app",
    ]

    failed = 0
    for mod in modules:
        try:
            importlib.import_module(mod)
            print(f"  OK    {mod}")
        except Exception as exc:
            print(f"  FAIL  {mod}: {exc}")
            failed += 1

    if failed:
        print(f"\n{failed} module(s) failed to import.")
        return 1
    print(f"\nAll {len(modules)} modules imported successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
