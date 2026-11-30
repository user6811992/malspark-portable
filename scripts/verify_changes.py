"""Verify all changes: compileall + import + mock scan + ruff.

Usage:
    python scripts/verify_changes.py
    python scripts/verify_changes.py --skip-ruff   # skip ruff (if not installed)

Runs the full test matrix required before pushing:
  1. compileall (src + scripts)
  2. import check (core modules)
  3. mock scan (test_intake_mock.py)
  4. ruff check src
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str], label: str) -> bool:
    print(f"\n=== {label} ===")
    print(f"$ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=ROOT)
    ok = result.returncode == 0
    print(f"{'PASS' if ok else 'FAIL'} (exit {result.returncode})")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify all changes before pushing")
    parser.add_argument("--skip-ruff", action="store_true", help="Skip ruff check")
    parser.add_argument("--skip-mock", action="store_true", help="Skip mock scan")
    args = parser.parse_args()

    all_pass = True

    # 1. compileall
    all_pass &= run([sys.executable, "-m", "compileall", "-q", "src", "scripts"], "Compile check")

    # 2. import check
    print("\n=== Import check ===")
    import_ok = True
    for mod in ["malspark.core.config", "malspark.core.data_paths", "malspark.cli"]:
        try:
            subprocess.run(
                [sys.executable, "-c", f"import {mod}"],
                cwd=ROOT,
                check=True,
                capture_output=True,
                env={"PYTHONPATH": str(ROOT / "src"), **__import__("os").environ},
            )
            print(f"  PASS  import {mod}")
        except subprocess.CalledProcessError as exc:
            print(f"  FAIL  import {mod}: {exc.stderr.decode()[:200]}")
            import_ok = False
    all_pass &= import_ok

    # 3. mock scan
    if not args.skip_mock:
        all_pass &= run([sys.executable, "scripts/test_intake_mock.py"], "Mock scan")

    # 4. ruff
    if not args.skip_ruff:
        all_pass &= run([sys.executable, "-m", "ruff", "check", "src"], "Ruff check")

    print(f"\n{'='*40}")
    print(f"OVERALL: {'PASS' if all_pass else 'FAIL'}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
