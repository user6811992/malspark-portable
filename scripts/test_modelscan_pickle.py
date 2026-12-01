"""Test modelscan detection against malicious pickle payloads.

Validates that modelscan + intake gate correctly detect pickle
deserialization attacks (like CVE-2024-24590 ClearML RCE).

Usage:
    python scripts/test_modelscan_pickle.py
"""

from __future__ import annotations

import os
import pickle
import subprocess
import sys
import tempfile
from pathlib import Path

GATE = Path("scripts/modelscan_intake_gate.py")


def make_malicious_pickle(path: Path) -> None:
    """Create a pickle with os.system (modelscan should flag as CRITICAL)."""
    import os

    class Malicious:
        def __reduce__(self):
            return (os.system, ("echo PWNED",))

    with open(path, "wb") as f:
        pickle.dump(Malicious(), f)


def make_clean_pickle(path: Path) -> None:
    """Create a benign pickle."""
    with open(path, "wb") as f:
        pickle.dump({"weights": [1, 2, 3], "config": "test"}, f)


def main() -> int:
    passed = 0
    failed = 0
    tmpdir = Path(tempfile.mkdtemp())
    malicious = tmpdir / "malicious_model.pkl"
    clean = tmpdir / "clean_model.pkl"
    make_malicious_pickle(malicious)
    make_clean_pickle(clean)

    sb = "C:\\Users\\poonjab\\AppData\\Local\\Temp\\opencode\\malspark-sandbox"
    env = os.environ.copy()
    env["MODELSCAN_PATH"] = f"{sb}\\repo\\.venv\\Scripts\\modelscan.exe"

    # Test 1: malicious pickle should be blocked (exit 1)
    result = subprocess.run(
        [sys.executable, str(GATE), str(malicious)],
        capture_output=True, text=True, timeout=60, env=env,
    )
    if result.returncode == 1:
        print("  PASS  malicious pickle blocked (exit 1)")
        passed += 1
    else:
        print(f"  FAIL  malicious pickle not blocked (exit {result.returncode})")
        failed += 1

    # Test 2: clean pickle should pass (exit 0)
    result = subprocess.run(
        [sys.executable, str(GATE), str(clean)],
        capture_output=True, text=True, timeout=60, env=env,
    )
    if result.returncode == 0:
        print("  PASS  clean pickle passes (exit 0)")
        passed += 1
    else:
        print(f"  FAIL  clean pickle blocked (exit {result.returncode})")
        failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
