"""Backup model files to a directory (with checksums).

Usage:
    python scripts/backup_models.py D:\\AiModels ./backup/
    python scripts/backup_models.py D:\\AiModels ./backup/ --verify
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

MODEL_EXTENSIONS = {".gguf", ".pkl", ".pickle", ".pt", ".pth", ".h5", ".onnx", ".safetensors", ".bin"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Backup model files with checksums")
    parser.add_argument("source", type=Path, help="Source directory")
    parser.add_argument("dest", type=Path, help="Destination directory")
    parser.add_argument("--verify", action="store_true", help="Verify checksums after copy")
    parser.add_argument("--extensions", nargs="*", help="File extensions to backup")
    args = parser.parse_args()

    if not args.source.is_dir():
        print(f"Not a directory: {args.source}", file=sys.stderr)
        return 2

    exts = set(args.extensions) if args.extensions else MODEL_EXTENSIONS
    files = sorted(p for p in args.source.rglob("*") if p.is_file() and p.suffix.lower() in exts)

    if not files:
        print("No model files found.")
        return 0

    args.dest.mkdir(parents=True, exist_ok=True)
    manifest = []

    for f in files:
        rel = f.relative_to(args.source)
        dst = args.dest / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dst)
        checksum = sha256_file(dst)
        manifest.append({"file": str(rel), "size": f.stat().st_size, "sha256": checksum})
        print(f"  Backed up: {rel} ({f.stat().st_size // (1024*1024)} MB)")

    manifest_path = args.dest / "backup_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nBacked up {len(files)} file(s). Manifest: {manifest_path}")

    if args.verify:
        print("\nVerifying checksums...")
        ok = True
        for entry in manifest:
            p = args.dest / entry["file"]
            if sha256_file(p) != entry["sha256"]:
                print(f"  MISMATCH: {entry['file']}")
                ok = False
        if ok:
            print("  All checksums verified.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
