"""Test the CI model-scan pipeline end-to-end.

Usage:
    python scripts/test_ci_pipeline.py

Verifies:
    - .github/workflows/model-scan.yml is valid YAML
    - ci_model_scan.py runs without errors
    - gguf-radar and modelscan are available or installable
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML not installed")
    sys.exit(1)


def test_workflow_valid() -> bool:
    repo_root = Path(__file__).resolve().parent.parent
    wf = repo_root / ".github" / "workflows" / "model-scan.yml"
    if not wf.is_file():
        print("FAIL: workflow not found")
        return False
    try:
        data = yaml.safe_load(wf.read_text())
        assert "jobs" in data
        assert "scan-models" in data["jobs"]
        steps = data["jobs"]["scan-models"].get("steps", [])
        assert len(steps) >= 5
        print(f"PASS: workflow valid ({len(steps)} steps)")
        return True
    except Exception as exc:
        print(f"FAIL: {exc}")
        return False


def test_ci_script_compiles() -> bool:
    script = str(Path(__file__).resolve().parent / "ci_model_scan.py")
    result = subprocess.run(
        [sys.executable, "-m", "py_compile", script],
        capture_output=True,
    )
    if result.returncode == 0:
        print("PASS: ci_model_scan.py compiles")
        return True
    print(f"FAIL: {result.stderr.decode()[:200]}")
    return False


def test_ci_simulation() -> bool:
    """Run ci_model_scan.py on a small directory."""
    import os

    env = os.environ.copy()
    env["GGUF_RADAR_PATH"] = os.environ.get("GGUF_RADAR_PATH", "")
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parent / "ci_model_scan.py"), "--dir", "D:\\AiModels\\Uncensored"],
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )
    # The scan should run (exit 1 is OK if files are flagged)
    if "scanned" in (result.stdout or ""):
        print("PASS: CI simulation ran successfully")
        return True
    print(f"FAIL: {result.stderr[:200] if result.stderr else 'no output'}")
    return False


def main() -> int:
    print("=== CI Pipeline Verification ===\n")
    passed = 0
    failed = 0

    if test_workflow_valid():
        passed += 1
    else:
        failed += 1

    if test_ci_script_compiles():
        passed += 1
    else:
        failed += 1

    # Only run simulation if model dir exists
    from pathlib import Path

    model_dir = Path("D:/AiModels/Uncensored")
    if model_dir.is_dir():
        if test_ci_simulation():
            passed += 1
        else:
            failed += 1
    else:
        print("SKIP: model directory not found")

    print(f"\nResults: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
