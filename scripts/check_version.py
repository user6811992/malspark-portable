"""Check Python and package versions.

Usage:
    python scripts/check_version.py
    python scripts/check_version.py --packages typer pydantic
"""

from __future__ import annotations

import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Check versions")
    parser.add_argument("--packages", nargs="*", default=["typer", "pydantic", "langchain_core", "ruff", "modelscan"], help="Packages to check")
    args = parser.parse_args()

    print(f"Python: {sys.version}")
    print()

    for pkg in args.packages:
        try:
            mod = __import__(pkg.replace("-", "_"))
            version = getattr(mod, "__version__", "unknown")
            print(f"  {pkg:20s} {version}")
        except ImportError:
            print(f"  {pkg:20s} NOT INSTALLED")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
