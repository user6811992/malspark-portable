"""Mithridatium intake gate: backdoor detection for pretrained models (optional).

Wraps oss-slu/mithridatium for backdoor/data-poisoning detection. This is a
research-grade tool requiring PyTorch + training; if not installed, the gate
skips gracefully (exit 0).

Usage:
    python scripts/mithridatium_intake_gate.py path/to/model.pt
    python scripts/mithridatium_intake_gate.py path/to/model.pt --json

Exit codes:
    0  CLEAN or SKIP (safe to analyze / tool not available)
    1  BACKDOOR DETECTED (blocked)
    2  ERROR
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def find_mithridatium() -> str | None:
    """Locate the mithridatium CLI or module."""
    import os

    env = os.environ.get("MITHRIDATIUM_PATH")
    if env and Path(env).is_file():
        return env
    # Check if installed as a Python module
    try:
        import mithridatium  # noqa: F401

        return "module"
    except ImportError:
        pass
    return shutil.which("mithridatium")


def scan(path: Path) -> tuple[str, str]:
    """Run mithridatium on a file. Returns (verdict, raw_output)."""
    tool = find_mithridatium()
    if tool is None:
        return "SKIP", "mithridatium not installed (research-grade, requires PyTorch + training)"

    if tool == "module":
        # Run via python -m
        try:
            result = subprocess.run(
                [sys.executable, "-m", "mithridatium", "scan", str(path)],
                capture_output=True,
                text=True,
                timeout=600,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return "ERROR", str(exc)
    else:
        try:
            result = subprocess.run(
                [tool, "scan", str(path)],
                capture_output=True,
                text=True,
                timeout=600,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return "ERROR", str(exc)

    output = (result.stdout or "") + (result.stderr or "")
    # Mithridatium outputs "backdoor detected" or "clean"
    low = output.lower()
    if "backdoor" in low and "detect" in low:
        return "BACKDOOR", output.strip()
    if "clean" in low or "no backdoor" in low:
        return "CLEAN", output.strip()
    if result.returncode != 0:
        return "ERROR", output.strip()
    return "SKIP", output.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Mithridatium backdoor detection gate")
    parser.add_argument("path", type=Path, help="Path to a model file")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    if not args.path.is_file():
        print(f"File not found: {args.path}", file=sys.stderr)
        return 2

    verdict, output = scan(args.path)

    if args.json:
        print(json.dumps({"file": str(args.path), "verdict": verdict, "detail": output[:500]}))
    else:
        print(f"[{verdict}] {args.path}")

    if verdict == "BACKDOOR":
        return 1
    if verdict == "ERROR":
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
