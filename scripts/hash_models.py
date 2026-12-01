"""Compute and verify SHA256 hashes for model files.

Usage:
    python scripts/hash_models.py D:\\AiModels
    python scripts/hash_models.py D:\\AiModels --output hashes.json
    python scripts/hash_models.py --verify hashes.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

MODEL_EXTENSIONS = {".gguf", ".pkl", ".pickle", ".pt", ".pth", ".h5", ".onnx", ".safetensors", ".bin"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Hash model files")
    parser.add_argument("directory", type=Path, nargs="?", help="Directory to hash")
    parser.add_argument("--output", "-o", type=Path, help="Write hashes to JSON file")
    parser.add_argument("--verify", type=Path, help="Verify against a hash file")
    args = parser.parse_args()

    if args.verify:
        data = json.loads(args.verify.read_text())
        ok = True
        for entry in data:
            p = Path(entry["file"])
            if not p.is_file():
                print(f"  MISSING: {entry['file']}")
                ok = False
                continue
            actual = sha256_file(p)
            if actual != entry["sha256"]:
                print(f"  MISMATCH: {entry['file']}")
                ok = False
            else:
                print(f"  OK: {entry['file']}")
        print(f"\n{'All verified' if ok else 'Verification FAILED'}")
        return 0 if ok else 1

    if not args.directory or not args.directory.is_dir():
        print("Directory required.", file=__import__("sys").stderr)
        return 2

    exts = MODEL_EXTENSIONS
    files = sorted(p for p in args.directory.rglob("*") if p.is_file() and p.suffix.lower() in exts)
    entries = []
    for f in files:
        h = sha256_file(f)
        entries.append({"file": str(f), "size": f.stat().st_size, "sha256": h})
        print(f"  {h}  {f}")

    if args.output:
        args.output.write_text(json.dumps(entries, indent=2), encoding="utf-8")
        print(f"\nWrote {len(entries)} hashes to {args.output}")

    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
