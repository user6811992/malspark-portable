"""Check all environment-related scripts.

Usage:
    python scripts/check_all_env.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    scripts = [
        "scripts/check_env_vars.py",
        "scripts/check_python.py",
        "scripts/check_paths.py",
        "scripts/check_structure.py",
        "scripts/list_env.py",
        "scripts/report_env.py",
        "scripts/validate_env.py",
    ]
    all_pass = True
    for script in scripts:
        print(f"\n{'='*40}")
        print(f"Running: {script}")
        print(f"{'='*40}")
        result = subprocess.run([sys.executable, script], cwd=ROOT)
        ok = result.returncode == 0
        all_pass &= ok
        print(f"{'PASS' if ok else 'FAIL'}: {script}")

    print(f"\n{'='*40}")
    print(f"OVERALL: {'PASS' if all_pass else 'FAIL'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
