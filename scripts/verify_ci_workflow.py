"""Verify the model-scan CI workflow is valid and testable locally.

Usage:
    python scripts/verify_ci_workflow.py

Checks:
    - .github/workflows/model-scan.yml exists and is valid YAML
    - All referenced tools are available or installable
    - Simulates the CI scan on local model files
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML not installed. Install with: uv pip install pyyaml")
    sys.exit(1)


def check_workflow() -> bool:
    """Validate the model-scan.yml workflow file."""
    workflow = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "model-scan.yml"
    if not workflow.is_file():
        print("FAIL: .github/workflows/model-scan.yml not found")
        return False
    try:
        data = yaml.safe_load(workflow.read_text())
        if not isinstance(data, dict):
            print("FAIL: workflow is not a valid YAML dict")
            return False
        if "jobs" not in data:
            print("FAIL: workflow has no jobs")
            return False
        if "scan-models" not in data["jobs"]:
            print("FAIL: workflow has no scan-models job")
            return False
        steps = data["jobs"]["scan-models"].get("steps", [])
        if len(steps) < 3:
            print("FAIL: workflow has too few steps")
            return False
        print("PASS: workflow YAML is valid")
        print(f"  Jobs: {list(data['jobs'].keys())}")
        print(f"  Steps: {len(steps)}")
        return True
    except Exception as exc:
        print(f"FAIL: YAML parse error: {exc}")
        return False


def check_tools() -> bool:
    """Check if required tools are available."""
    import shutil

    tools = {"gguf-radar": "GGUF_RADAR_PATH", "modelscan": "MODELSCAN_PATH"}
    all_ok = True
    for name, env_var in tools.items():
        import os

        env = os.environ.get(env_var)
        if env and Path(env).is_file():
            print(f"PASS: {name} found via {env_var}")
        elif shutil.which(name):
            print(f"PASS: {name} found on PATH")
        else:
            print(f"WARN: {name} not found (optional, CI installs it)")
            all_ok = False
    return True  # Tools are optional locally


def simulate_ci(model_dir: Path) -> bool:
    """Simulate the CI scan locally."""
    print(f"\nSimulating CI scan on {model_dir}...")
    result = subprocess.run(
        [sys.executable, "scripts/ci_model_scan.py", "--dir", str(model_dir)],
        capture_output=True,
        text=True,
        timeout=600,
    )
    print(result.stdout[-500:] if result.stdout else "")
    if result.returncode != 0:
        print("CI simulation: FAILED (some files flagged)")
        return False
    print("CI simulation: PASSED")
    return True


def main() -> int:
    print("=== CI Workflow Verification ===\n")
    ok = True
    ok = check_workflow() and ok
    check_tools()  # optional
    print()

    # Simulate CI if model dir provided
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", type=Path, help="Model directory to scan")
    args = parser.parse_args()

    if args.dir:
        ok = simulate_ci(args.dir) and ok

    print(f"\n{'='*40}")
    if ok:
        print("All checks passed.")
        return 0
    else:
        print("Some checks failed.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
