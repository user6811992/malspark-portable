"""Check disk space for model storage.

Usage:
    python scripts/check_disk.py
    python scripts/check_disk.py --path D:\\AiModels
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Check disk space")
    parser.add_argument("--path", type=Path, default=Path("."), help="Path to check")
    args = parser.parse_args()

    path = args.path.resolve()
    if not path.exists():
        print(f"Path does not exist: {path}", file=__import__("sys").stderr)
        return 2

    usage = shutil.disk_usage(path)
    total_gb = usage.total / (1024 ** 3)
    used_gb = usage.used / (1024 ** 3)
    free_gb = usage.free / (1024 ** 3)
    pct = (usage.used / usage.total) * 100

    print(f"Path: {path}")
    print(f"Total: {total_gb:.1f} GB")
    print(f"Used:  {used_gb:.1f} GB ({pct:.1f}%)")
    print(f"Free:  {free_gb:.1f} GB")

    if free_gb < 5:
        print("\nWARNING: Less than 5 GB free. Model files may not fit.")
        return 1
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
