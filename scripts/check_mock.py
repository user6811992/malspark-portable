"""Run the mock scan test.

Usage:
    python scripts/check_mock.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    result = subprocess.run([sys.executable, "scripts/test_intake_mock.py"], cwd=ROOT)
    if result.returncode != 0:
        print("\nMock scan: FAILED")
    else:
        print("\nMock scan: PASSED")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
