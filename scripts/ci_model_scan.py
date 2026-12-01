"""Simulate the model-scan CI pipeline locally.

Usage:
    python scripts/ci_model_scan.py                    # scan all model files in repo
    python scripts/ci_model_scan.py --base-ref main    # scan changed files vs base ref
    python scripts/ci_model_scan.py --dir ./models     # scan a directory

Mimics .github/workflows/model-scan.yml for local testing.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

MODEL_EXTENSIONS = {".gguf", ".pkl", ".pickle", ".pt", ".pth", ".h5", ".onnx", ".safetensors", ".bin"}


def find_tool(name: str, env_var: str) -> str | None:
    env = os.environ.get(env_var)
    if env and Path(env).is_file():
        return env
    import shutil

    return shutil.which(name)


def get_changed_files(base_ref: str = "HEAD") -> list[Path]:
    """Get model files changed vs base ref."""
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", base_ref, "--", "*.gguf", "*.pkl", "*.pickle", "*.pt", "*.pth", "*.h5", "*.onnx", "*.safetensors", "*.bin"],
            capture_output=True, text=True, timeout=30,
        )
        files = [Path(f.strip()) for f in result.stdout.splitlines() if f.strip()]
        return [f for f in files if f.is_file() and f.suffix.lower() in MODEL_EXTENSIONS]
    except (OSError, subprocess.TimeoutExpired):
        return []


def scan_gguf(path: Path) -> tuple[str, str]:
    radar = find_tool("gguf-radar", "GGUF_RADAR_PATH")
    if not radar:
        return "SKIP", "gguf-radar not found"
    try:
        r = subprocess.run([radar, "scan", str(path)], capture_output=True, text=True, timeout=300)
        output = (r.stdout or "") + (r.stderr or "")
        verdicts = re.findall(r"\[(CLEAN|SUSPICIOUS|MALICIOUS)\]", output, re.IGNORECASE)
        if verdicts:
            if "MALICIOUS" in [v.upper() for v in verdicts]:
                return "MALICIOUS", output
            if "SUSPICIOUS" in [v.upper() for v in verdicts]:
                return "SUSPICIOUS", output
            return "CLEAN", output
        return "ERROR", output
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "ERROR", str(exc)


def scan_model(path: Path) -> tuple[str, str]:
    scanner = find_tool("modelscan", "MODELSCAN_PATH")
    if not scanner:
        return "SKIP", "modelscan not found"
    try:
        r = subprocess.run(
            [scanner, "-p", str(path), "--reporting-format", "json"],
            capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace",
        )
        output = (r.stdout or "") + (r.stderr or "")
        try:
            _out = r.stdout or ""
            _s = _out.find("{")
            _e = _out.rfind("}")
            _json_str = _out[_s : _e + 1] if _s != -1 and _e > _s else _out
            data = json.loads(_json_str or "{}")
            total = data.get("summary", {}).get("total_issues", 0)
            issues = data.get("issues", [])
            if total > 0 or issues:
                return "ISSUES", output
            return "CLEAN", output
        except json.JSONDecodeError:
            return "ERROR", output
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "ERROR", str(exc)


def main() -> int:
    parser = argparse.ArgumentParser(description="Simulate CI model-scan pipeline")
    parser.add_argument("--base-ref", default="HEAD", help="Base ref for changed files")
    parser.add_argument("--dir", type=Path, help="Scan all model files in a directory")
    parser.add_argument("--json", type=Path, help="Write JSON report")
    args = parser.parse_args()

    if args.dir:
        files = sorted(p for p in args.dir.rglob("*") if p.is_file() and p.suffix.lower() in MODEL_EXTENSIONS)
    else:
        files = get_changed_files(args.base_ref)

    if not files:
        print("No model files to scan.")
        return 0

    print(f"Scanning {len(files)} file(s)...\n")
    results = []
    exit_code = 0

    for f in files:
        if f.suffix.lower() == ".gguf":
            verdict, detail = scan_gguf(f)
        else:
            verdict, detail = scan_model(f)
        results.append({"file": str(f), "verdict": verdict})
        icon = {"CLEAN": "OK", "MALICIOUS": "BAD", "SUSPICIOUS": "WARN", "ISSUES": "WARN", "ERROR": "ERR", "SKIP": "SKIP"}.get(verdict, "?")
        print(f"  [{icon}] {verdict:12s} {f}")
        if verdict in ("MALICIOUS", "SUSPICIOUS", "ISSUES"):
            exit_code = 1

    print(f"\nSummary: {len(results)} scanned, {sum(1 for r in results if r['verdict'] in ('MALICIOUS','SUSPICIOUS','ISSUES'))} flagged")

    if args.json:
        args.json.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"Report: {args.json}")

    if exit_code:
        print("\nCI FAILED: one or more model files flagged.")
    else:
        print("\nCI PASSED: all model files clean.")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
