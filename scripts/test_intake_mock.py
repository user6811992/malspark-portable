"""Test intake gates with mocked scanner output.

Simulates gguf-radar/modelscan returning CLEAN, SUSPICIOUS, MALICIOUS, ISSUES
to verify the intake gate correctly blocks or allows.

Usage:
    python scripts/test_intake_mock.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

GATE = Path("scripts/gguf_intake_gate.py")
MODELSCAN_GATE = Path("scripts/modelscan_intake_gate.py")


def make_mock_radar(tmpdir: Path, verdict: str) -> Path:
    """Create a mock gguf-radar executable that prints a given verdict."""
    mock = tmpdir / "mock_radar.py"
    mock.write_text(
        f'import sys\nprint("[{verdict}] fake_model.gguf")\n'
        f'print("Summary: 1 target(s) | MALICIOUS={1 if verdict=="MALICIOUS" else 0} SUSPICIOUS={1 if verdict=="SUSPICIOUS" else 0} CLEAN={1 if verdict=="CLEAN" else 0} ERROR=0")\n',
        encoding="utf-8",
    )
    return mock


def make_mock_modelscan(tmpdir: Path, verdict: str) -> Path:
    """Create a mock modelscan executable that returns a given verdict."""
    mock = tmpdir / "mock_modelscan.py"
    if verdict == "ISSUES":
        data = {"summary": {"total_issues": 1}, "issues": [{"severity": "HIGH"}]}
    else:
        data = {"summary": {"total_issues": 0}, "issues": []}
    mock.write_text(
        f'import sys, json\nprint(json.dumps({json.dumps(data)}))\n',
        encoding="utf-8",
    )
    return mock


def run_gate(gate: Path, model_path: Path, tool_path: Path, env_var: str) -> int:
    env = os.environ.copy()
    env[env_var] = str(tool_path)
    # Make the mock executable runnable via python
    if tool_path.suffix == ".py":
        # Wrap in a .bat/.sh or use python -m
        pass
    result = subprocess.run(
        [sys.executable, str(gate), str(model_path)],
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
    )
    return result.returncode


def main() -> int:
    passed = 0
    failed = 0
    tmpdir = Path(tempfile.mkdtemp())

    # Create a fake model file
    fake_gguf = tmpdir / "fake_model.gguf"
    fake_gguf.write_bytes(b"GGUF" + b"\x00" * 100)
    fake_model = tmpdir / "fake_model.pkl"
    fake_model.write_bytes(b"pickle data")

    # Test gguf_intake_gate with various verdicts
    for verdict, expected_rc in [("CLEAN", 0), ("SUSPICIOUS", 1), ("MALICIOUS", 1)]:
        mock = make_mock_radar(tmpdir, verdict)
        # The gate calls the tool directly; mock is a .py, so set GGUF_RADAR_PATH
        # to a wrapper. Instead, monkeypatch by creating a .bat (Windows) or .sh.
        if sys.platform == "win32":
            wrapper = tmpdir / "mock_radar.bat"
            wrapper.write_text(f'@echo off\npython "{mock}" %*\n', encoding="utf-8")
        else:
            wrapper = tmpdir / "mock_radar.sh"
            wrapper.write_text(f'#!/bin/sh\npython3 "{mock}" "$@"\n', encoding="utf-8")
            wrapper.chmod(0o755)

        env = os.environ.copy()
        env["GGUF_RADAR_PATH"] = str(wrapper)
        result = subprocess.run(
            [sys.executable, str(GATE), str(fake_gguf)],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
        )
        if result.returncode == expected_rc:
            print(f"  PASS  gguf gate: {verdict} -> exit {result.returncode} (expected {expected_rc})")
            passed += 1
        else:
            print(f"  FAIL  gguf gate: {verdict} -> exit {result.returncode} (expected {expected_rc})")
            print(f"        stdout: {result.stdout[:200]}")
            failed += 1

    # Test modelscan_intake_gate with various verdicts
    for verdict, expected_rc in [("CLEAN", 0), ("ISSUES", 1)]:
        mock = make_mock_modelscan(tmpdir, verdict)
        if sys.platform == "win32":
            wrapper = tmpdir / "mock_modelscan.bat"
            wrapper.write_text(f'@echo off\npython "{mock}" %*\n', encoding="utf-8")
        else:
            wrapper = tmpdir / "mock_modelscan.sh"
            wrapper.write_text(f'#!/bin/sh\npython3 "{mock}" "$@"\n', encoding="utf-8")
            wrapper.chmod(0o755)

        env = os.environ.copy()
        env["MODELSCAN_PATH"] = str(wrapper)
        result = subprocess.run(
            [sys.executable, str(MODELSCAN_GATE), str(fake_model)],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
        )
        if result.returncode == expected_rc:
            print(f"  PASS  modelscan gate: {verdict} -> exit {result.returncode} (expected {expected_rc})")
            passed += 1
        else:
            print(f"  FAIL  modelscan gate: {verdict} -> exit {result.returncode} (expected {expected_rc})")
            print(f"        stdout: {result.stdout[:200]}")
            failed += 1

    # Test 3: missing tool (should skip gracefully, exit 0)
    env = os.environ.copy()
    env["GGUF_RADAR_PATH"] = str(tmpdir / "nonexistent")
    result = subprocess.run(
        [sys.executable, str(GATE), str(fake_gguf)],
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
    )
    if result.returncode == 0:
        print(f"  PASS  gguf gate: missing tool -> exit 0 (skip)")
        passed += 1
    else:
        print(f"  FAIL  gguf gate: missing tool -> exit {result.returncode} (expected 0)")
        failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
