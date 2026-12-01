"""Check system uptime and resource usage.

Usage:
    python scripts/check_uptime.py
"""

from __future__ import annotations

import platform
import sys


def main() -> int:
    print(f"Platform: {platform.platform()}")
    print(f"Machine: {platform.machine()}")
    print(f"Processor: {platform.processor()}")
    print(f"Python: {sys.version.split()[0]}")

    try:
        import psutil

        print(f"\nCPU: {psutil.cpu_count()} cores, {psutil.cpu_percent()}% usage")
        mem = psutil.virtual_memory()
        print(f"Memory: {mem.used // (1024**3)} GB / {mem.total // (1024**3)} GB ({mem.percent}%)")
        disk = psutil.disk_usage("/")
        print(f"Disk: {disk.used // (1024**3)} GB / {disk.total // (1024**3)} GB ({disk.percent}%)")
    except ImportError:
        print("\npsutil not installed. Skipping resource details.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
