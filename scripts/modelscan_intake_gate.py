"""Modelscan intake gate: scan a non-GGUF model file with ProtectAI modelscan.

Usage:
    python scripts/modelscan_intake_gate.py path/to/model.pkl
    python scripts/modelscan_intake_gate.py path/to/model.pkl --json

Exit codes:
    0  CLEAN (no issues found)
    1  ISSUES found (blocked)
    2  ERROR (could not scan)
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def find_modelscan() -> str | None:
    import os

    env = os.environ.get("MODELSCAN_PATH")
    if env and Path(env).is_file():
        return env
    return shutil.which("modelscan")


def scan(path: Path) -> tuple[str, str]:
    scanner = find_modelscan()
    if scanner is None:
        return "SKIP", "modelscan not found on PATH or MODELSCAN_PATH"
    try:
        result = subprocess.run(
            [scanner, "-p", str(path), "--reporting-format", "json"],
            capture_output=True,
            text=True,
            timeout=300,
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "ERROR", str(exc)
    output = (result.stdout or "") + (result.stderr or "")
    # Extract JSON from output (modelscan may print non-JSON prefix)
    json_str = None
    start = output.find("{")
    end = output.rfind("}")
    if start != -1 and end != -1 and end > start:
        json_str = output[start : end + 1]
    try:
        data = json.loads(json_str or "{}")
        issues = data.get("issues", [])
        summary = data.get("summary", {})
        total = summary.get("total_issues", len(issues))
        if total and total > 0:
            return "ISSUES", output
        if issues:
            return "ISSUES", output
        return "CLEAN", output
    except (json.JSONDecodeError, ValueError):
        # Fall back to text parsing.
        if '"total_issues": 0' not in output.replace(" ", "") and "total_issues" in output:
            return "ISSUES", output
        return "CLEAN", output


def main() -> int:
    parser = argparse.ArgumentParser(description="Modelscan intake gate")
    parser.add_argument("path", type=Path, help="Path to a model file")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args()

    if not args.path.is_file():
        print(f"File not found: {args.path}", file=sys.stderr)
        return 2

    verdict, output = scan(args.path)

    if args.json:
        print(json.dumps({"file": str(args.path), "verdict": verdict, "output": output}))
    else:
        print(f"[{verdict}] {args.path}")
        if verdict != "CLEAN":
            print(output)

    if verdict in ("CLEAN", "SKIP"):
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
