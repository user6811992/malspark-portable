"""Run all test scripts.

Usage:
    python scripts/check_all_test.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    test_scripts = sorted(Path("scripts").glob("test_*.py"))
    all_pass = True
    for script in test_scripts:
        print(f"\n{'='*40}")
        print(f"Running: {script.name}")
        print(f"{'='*40}")
        result = subprocess.run([sys.executable, str(script)], cwd=ROOT)
        ok = result.returncode == 0
        all_pass &= ok
        print(f"{'PASS' if ok else 'FAIL'}: {script.name}")

    print(f"\n{'='*40}")
    print(f"OVERALL: {'PASS' if all_pass else 'FAIL'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
