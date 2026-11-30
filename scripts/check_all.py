"""Run all checks (compile, imports, mock, ruff) in one command.

Usage:
    python scripts/check_all.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(script: str) -> bool:
    result = subprocess.run([sys.executable, script], cwd=ROOT)
    return result.returncode == 0


def main() -> int:
    checks = [
        ("Compile", "scripts/check_compile.py"),
        ("Imports", "scripts/check_imports.py"),
        ("Mock scan", "scripts/check_mock.py"),
        ("Ruff", "scripts/check_ruff.py"),
    ]

    all_pass = True
    for name, script in checks:
        print(f"\n{'='*40}")
        print(f"Running: {name}")
        print(f"{'='*40}")
        ok = run(script)
        all_pass &= ok
        print(f"{'PASS' if ok else 'FAIL'}: {name}")

    print(f"\n{'='*40}")
    print(f"OVERALL: {'PASS' if all_pass else 'FAIL'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
