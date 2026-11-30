"""Check Python version and installed packages.

Usage:
    python scripts/check_python.py
    python scripts/check_python.py --packages typer pydantic langchain-core
"""

from __future__ import annotations

import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Python environment")
    parser.add_argument("--packages", nargs="*", default=["typer", "pydantic", "langchain_core", "ruff"], help="Packages to check")
    args = parser.parse_args()

    print(f"Python: {sys.version}")
    print(f"Executable: {sys.executable}")

    print("\nPackage check:")
    missing = []
    for pkg in args.packages:
        try:
            mod = __import__(pkg.replace("-", "_"))
            version = getattr(mod, "__version__", "unknown")
            print(f"  {pkg:20s} OK ({version})")
        except ImportError:
            print(f"  {pkg:20s} MISSING")
            missing.append(pkg)

    if missing:
        print(f"\nMissing packages: {', '.join(missing)}")
        print("Install with: uv pip install " + " ".join(missing))
        return 1
    print("\nAll packages available.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
