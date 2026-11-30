"""Summarize model files in a directory.

Usage:
    python scripts/summarize_models.py D:\\AiModels
    python scripts/summarize_models.py D:\\AiModels --json summary.json
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

MODEL_EXTENSIONS = {".gguf", ".pkl", ".pickle", ".pt", ".pth", ".h5", ".onnx", ".safetensors", ".bin"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize model files")
    parser.add_argument("directory", type=Path, help="Directory to summarize")
    parser.add_argument("--json", type=Path, help="Write JSON summary")
    args = parser.parse_args()

    if not args.directory.is_dir():
        print(f"Not a directory: {args.directory}", file=__import__("sys").stderr)
        return 2

    files = [p for p in args.directory.rglob("*") if p.is_file() and p.suffix.lower() in MODEL_EXTENSIONS]
    by_ext = Counter(p.suffix.lower() for p in files)
    total_size = sum(p.stat().st_size for p in files)
    by_dir = Counter(str(p.parent.relative_to(args.directory)) for p in files)

    print(f"Directory: {args.directory}")
    print(f"Total files: {len(files)}")
    print(f"Total size: {total_size / (1024**3):.2f} GB")
    print("\nBy extension:")
    for ext, count in by_ext.most_common():
        print(f"  {ext:15s} {count:4d}")
    print("\nBy subdirectory (top 10):")
    for d, count in by_dir.most_common(10):
        print(f"  {d:40s} {count:4d}")

    if args.json:
        summary = {
            "total_files": len(files),
            "total_size_gb": round(total_size / (1024**3), 2),
            "by_extension": dict(by_ext),
            "by_directory": dict(by_dir.most_common(20)),
        }
        args.json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"\nSummary written to {args.json}")

    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
