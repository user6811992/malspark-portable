"""Test detection against a known-suspicious model fixture.

Validates that gguf-radar + intake gate correctly flag the LFM3-Omni-2B
model (confirmed SUSPICIOUS: chat template logic bomb) and that sanitizing
it produces a CLEAN file.

Usage:
    python scripts/test_known_malicious.py
    python scripts/test_known_malicious.py --model path/to/LFM3-Omni-2B-Q8_0.gguf
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_MODEL = Path(r"D:\AiModels\Uncensored\LFM3-Omni-2B-Q8_0.gguf")


def find_radar() -> str | None:
    env = os.environ.get("GGUF_RADAR_PATH")
    if env and Path(env).is_file():
        return env
    import shutil

    return shutil.which("gguf-radar")


def run_gate(model: Path) -> int:
    return subprocess.run(
        [sys.executable, "scripts/gguf_intake_gate.py", str(model)],
        capture_output=True, text=True, timeout=300,
    ).returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Test known-malicious detection")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL, help="Path to known-suspicious GGUF")
    args = parser.parse_args()

    passed = 0
    failed = 0

    if not args.model.is_file():
        print(f"SKIP: model not found: {args.model}")
        print("Set --model to a known-suspicious GGUF file.")
        return 0

    radar = find_radar()
    if radar is None:
        print("SKIP: gguf-radar not found. Set GGUF_RADAR_PATH.")
        return 0

    # Test 1: known-suspicious model should be blocked (exit 1)
    rc = run_gate(args.model)
    if rc == 1:
        print(f"  PASS  known-suspicious model blocked (exit {rc})")
        passed += 1
    else:
        print(f"  FAIL  known-suspicious model not blocked (exit {rc}, expected 1)")
        failed += 1

    # Test 2: sanitize should produce a clean file
    tmpdir = Path(tempfile.mkdtemp())
    clean_path = tmpdir / "clean.gguf"
    sanitize_rc = subprocess.run(
        [sys.executable, "scripts/gguf_sanitize.py", str(args.model), "-o", str(clean_path), "--strip-template", "--verify"],
        capture_output=True, text=True, timeout=600,
    ).returncode
    if sanitize_rc == 0 and clean_path.is_file():
        print(f"  PASS  sanitize produced clean file (exit {sanitize_rc})")
        passed += 1
    else:
        print(f"  FAIL  sanitize failed (exit {sanitize_rc})")
        failed += 1

    # Test 3: sanitized file should pass intake gate (exit 0)
    if clean_path.is_file():
        rc = run_gate(clean_path)
        if rc == 0:
            print(f"  PASS  sanitized file passes gate (exit {rc})")
            passed += 1
        else:
            print(f"  FAIL  sanitized file still blocked (exit {rc}, expected 0)")
            failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
