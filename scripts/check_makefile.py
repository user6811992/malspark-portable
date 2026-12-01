"""Check that Makefile targets exist.

Usage:
    python scripts/check_makefile.py
"""

from __future__ import annotations

from pathlib import Path


def main() -> int:
    makefile = Path("Makefile")
    if not makefile.is_file():
        print("Makefile not found.")
        return 1
    targets = []
    for line in makefile.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("\t") and not line.startswith("#") and ":" in line:
            target = line.split(":")[0].strip()
            if target and not target.startswith("."):
                targets.append(target)
    print(f"Makefile targets ({len(targets)}):")
    for t in sorted(set(targets)):
        print(f"  {t}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
