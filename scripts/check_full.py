"""Run the complete verification suite.

Usage:
    python scripts/check_full.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    steps = [
        ("Compile (src)", [sys.executable, "-m", "compileall", "-q", "src"]),
        ("Compile (scripts)", [sys.executable, "-m", "compileall", "-q", "scripts"]),
        ("Mock scan", [sys.executable, "scripts/test_intake_mock.py"]),
        ("Ruff", [sys.executable, "-m", "ruff", "check", "src"]),
    ]

    all_pass = True
    for name, cmd in steps:
        print(f"\n{'='*50}")
        print(f"Step: {name}")
        print(f"{'='*50}")
        result = subprocess.run(cmd, cwd=ROOT)
        ok = result.returncode == 0
        all_pass &= ok
        print(f"{'PASS' if ok else 'FAIL'}: {name}")

    print(f"\n{'='*50}")
    print(f"OVERALL: {'PASS' if all_pass else 'FAIL'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
