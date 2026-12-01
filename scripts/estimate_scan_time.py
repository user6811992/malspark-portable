"""Estimate scan time based on model size and available resources.

Usage:
    python scripts/estimate_scan_time.py D:\\AiModels
    python scripts/estimate_scan_time.py --model D:\\AiModels\\model.gguf
"""

from __future__ import annotations

import argparse
from pathlib import Path

MODEL_EXTENSIONS = {".gguf", ".pkl", ".pickle", ".pt", ".pth", ".h5", ".onnx", ".safetensors", ".bin"}


def estimate_minutes(size_gb: float) -> str:
    # Rough estimates based on CPU-only scanning
    if size_gb < 1:
        return "< 1 min"
    if size_gb < 5:
        return "1-3 min"
    if size_gb < 15:
        return "3-10 min"
    return "10+ min (consider GPU offload)"


def main() -> int:
    parser = argparse.ArgumentParser(description="Estimate scan time for models")
    parser.add_argument("directory", type=Path, nargs="?", help="Directory to scan")
    parser.add_argument("--model", type=Path, help="Single model file")
    args = parser.parse_args()

    if args.model:
        if not args.model.is_file():
            print(f"Not found: {args.model}", file=__import__("sys").stderr)
            return 2
        size_gb = args.model.stat().st_size / (1024 ** 3)
        print(f"{args.model.name}: {size_gb:.2f} GB -> {estimate_minutes(size_gb)}")
        return 0

    if not args.directory or not args.directory.is_dir():
        print("Directory or --model required.", file=__import__("sys").stderr)
        return 2

    files = [p for p in args.directory.rglob("*") if p.is_file() and p.suffix.lower() in MODEL_EXTENSIONS]
    total_gb = 0
    for f in sorted(files, key=lambda p: p.stat().st_size, reverse=True):
        size_gb = f.stat().st_size / (1024 ** 3)
        total_gb += size_gb
        print(f"  {size_gb:6.2f} GB  {estimate_minutes(size_gb):>25s}  {f.name}")

    print(f"\nTotal: {len(files)} files, {total_gb:.2f} GB")
    print(f"Estimated total scan time: {estimate_minutes(total_gb)}")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
