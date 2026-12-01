"""List models in a directory with provenance scores.

Usage:
    python scripts/models_list.py ./models/
    python scripts/models_list.py ./models/ --json
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

MODEL_EXTENSIONS = {".gguf", ".pkl", ".pickle", ".pt", ".pth", ".h5", ".onnx", ".safetensors", ".bin"}


def score_file(path: Path) -> dict:
    result = {"file": str(path), "name": path.name, "size_mb": round(path.stat().st_size / (1024 * 1024), 1)}
    if path.suffix.lower() == ".gguf":
        radar = os.environ.get("GGUF_RADAR_PATH")
        if not radar:
            import shutil

            radar = shutil.which("gguf-radar")
        if radar:
            try:
                r = subprocess.run([radar, "scan", str(path)], capture_output=True, text=True, timeout=120)
                output = (r.stdout or "") + (r.stderr or "")
                import re

                verdicts = re.findall(r"\[(CLEAN|SUSPICIOUS|MALICIOUS)\]", output, re.IGNORECASE)
                result["verdict"] = verdicts[0].upper() if verdicts else "UNKNOWN"
            except Exception:
                result["verdict"] = "ERROR"
        else:
            result["verdict"] = "NO_SCANNER"
    else:
        result["verdict"] = "N/A"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="List models with provenance scores")
    parser.add_argument("directory", type=Path, help="Directory to scan")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument("--sort", choices=["name", "size"], default="name", help="Sort by name or size")
    parser.add_argument("--filter", help="Filter by file extension (e.g., .gguf)")
    args = parser.parse_args()

    if not args.directory.is_dir():
        print(f"Not a directory: {args.directory}", file=sys.stderr)
        return 2

    exts = MODEL_EXTENSIONS
    if args.filter:
        exts = {args.filter.lower()}
    files = [p for p in args.directory.rglob("*") if p.is_file() and p.suffix.lower() in exts]
    if not files:
        print("No model files found.")
        return 0

    if args.sort == "size":
        files.sort(key=lambda p: p.stat().st_size, reverse=True)
    else:
        files.sort(key=lambda p: p.name)

    results = [score_file(f) for f in files]

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print(f"{'File':<55} {'Size (MB)':>10} {'Verdict':>12}")
        print("-" * 80)
        for r in results:
            print(f"{r['name']:<55} {r['size_mb']:>10} {r['verdict']:>12}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
