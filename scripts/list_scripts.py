"""List all scripts in the scripts/ directory.

Usage:
    python scripts/list_scripts.py
    python scripts/list_scripts.py --category intake
"""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="List scripts")
    parser.add_argument("--category", help="Filter by category keyword")
    args = parser.parse_args()

    scripts_dir = Path(__file__).resolve().parent
    scripts = sorted(scripts_dir.rglob("*.py"))

    if args.category:
        scripts = [s for s in scripts if args.category.lower() in str(s).lower()]

    print(f"Scripts ({len(scripts)}):")
    for s in scripts:
        rel = s.relative_to(scripts_dir)
        # Read first docstring line
        desc = ""
        try:
            for line in s.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and not line.startswith('"""') is False:
                    if '"""' in line:
                        desc = line.strip('"').strip()
                        break
                    if line and not line.startswith('from') and not line.startswith('import'):
                        desc = line[:60]
                        break
        except Exception:
            pass
        print(f"  {str(rel):40s} {desc[:50]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
