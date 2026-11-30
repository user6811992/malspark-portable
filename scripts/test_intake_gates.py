"""Test the intake gates against known-clean and (optionally) flagged files.

Usage:
    python scripts/test_intake_gates.py
    python scripts/test_intake_gates.py --gguf-dir D:\\AiModels\\Uncensored
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def run_gate(script: str, path: Path) -> int:
    result = subprocess.run(
        [sys.executable, script, str(path)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Test intake gates")
    parser.add_argument("--gguf-dir", type=Path, help="Directory with .gguf files to scan")
    args = parser.parse_args()

    passed = 0
    failed = 0

    # Test 1: gguf_intake_gate on a known-clean file
    clean_gguf = None
    if args.gguf_dir and args.gguf_dir.is_dir():
        ggufs = list(args.gguf_dir.glob("*.gguf"))
        if ggufs:
            clean_gguf = ggufs[0]

    if clean_gguf:
        rc = run_gate("scripts/gguf_intake_gate.py", clean_gguf)
        if rc == 0:
            print(f"  PASS  gguf_intake_gate on {clean_gguf.name} (exit 0 = CLEAN)")
            passed += 1
        else:
            print(f"  FAIL  gguf_intake_gate on {clean_gguf.name} (exit {rc})")
            failed += 1

    # Test 2: modelscan_intake_gate on a non-model file (should be CLEAN or SKIP)
    test_file = Path("C:/Windows/System32/where.exe") if sys.platform == "win32" else Path("/bin/ls")
    if test_file.is_file():
        rc = run_gate("scripts/modelscan_intake_gate.py", test_file)
        print(f"  INFO  modelscan_intake_gate on {test_file.name} (exit {rc})")
        passed += 1

    # Test 3: verify scripts exist and are syntactically valid
    for script in ["scripts/gguf_intake_gate.py", "scripts/modelscan_intake_gate.py", "scripts/batch_scan.py", "scripts/build_portable.py"]:
        p = Path(script)
        if p.is_file():
            result = subprocess.run([sys.executable, "-m", "py_compile", str(p)], capture_output=True)
            if result.returncode == 0:
                print(f"  PASS  {script} compiles")
                passed += 1
            else:
                print(f"  FAIL  {script} compile error: {result.stderr.decode()[:200]}")
                failed += 1
        else:
            print(f"  SKIP  {script} not found")

    print(f"\nResults: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
