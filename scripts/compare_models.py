"""Compare two model files: metadata, size, provenance.

Usage:
    python scripts/compare_models.py model_a.gguf model_b.gguf
    python scripts/compare_models.py model_a.gguf model_b.gguf --hf-a org/model-a --hf-b org/model-b
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def gguf_info(path: Path) -> dict:
    import struct

    info = {"file": path.name, "size_mb": round(path.stat().st_size / (1024 * 1024), 1)}
    try:
        with open(path, "rb") as f:
            if f.read(4) != b"GGUF":
                return info
            struct.unpack("<I", f.read(4))
            n_tensors = struct.unpack("<Q", f.read(8))[0]
            n_kv = struct.unpack("<Q", f.read(8))[0]
            info["tensors"] = n_tensors

            def rs():
                n = struct.unpack("<Q", f.read(8))[0]
                return f.read(n).decode("utf-8", "replace")

            def sv(vt):
                if vt in (0, 1):
                    f.read(1)
                elif vt in (2, 3):
                    f.read(2)
                elif vt in (4, 5, 6):
                    f.read(4)
                elif vt == 7:
                    f.read(1)
                elif vt == 8:
                    rs()
                elif vt in (10, 11, 12):
                    f.read(8)
                elif vt == 9:
                    at = struct.unpack("<I", f.read(4))[0]
                    c = struct.unpack("<Q", f.read(8))[0]
                    for _ in range(c):
                        sv(at)

            for _ in range(n_kv):
                key = rs()
                vt = struct.unpack("<I", f.read(4))[0]
                if vt == 8:
                    val = rs()
                    if key in ("general.name", "general.architecture", "general.license"):
                        info[key.split(".")[-1]] = val
                else:
                    sv(vt)
    except Exception as exc:
        info["error"] = str(exc)
    return info


def hf_score(model_id: str) -> int | None:
    script = ROOT / "scripts" / "hf_provenance.py"
    if not script.is_file() or not model_id:
        return None
    try:
        r = subprocess.run(
            [sys.executable, str(script), model_id, "--json"],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode == 0:
            return json.loads(r.stdout or "{}").get("score")
    except Exception:
        pass
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two model files")
    parser.add_argument("file_a", type=Path)
    parser.add_argument("file_b", type=Path)
    parser.add_argument("--hf-a", help="HF model ID for file A")
    parser.add_argument("--hf-b", help="HF model ID for file B")
    args = parser.parse_args()

    if not args.file_a.is_file() or not args.file_b.is_file():
        print("Both files must exist.", file=sys.stderr)
        return 2

    a = gguf_info(args.file_a)
    b = gguf_info(args.file_b)

    sa = hf_score(args.hf_a) if args.hf_a else None
    sb = hf_score(args.hf_b) if args.hf_b else None

    print(f"{'Field':<20} {'A':<30} {'B':<30} {'Match':<6}")
    print("-" * 90)
    for key in ("name", "architecture", "license", "size_mb", "tensors"):
        va = str(a.get(key, "?"))
        vb = str(b.get(key, "?"))
        match = "yes" if va == vb else "NO"
        print(f"{key:<20} {va:<30} {vb:<30} {match:<6}")

    if sa is not None or sb is not None:
        print(f"{'hf_score':<20} {str(sa or '?'):<30} {str(sb or '?'):<30} {'yes' if sa == sb else 'NO' if sa and sb else '-'}")

    print(f"\nA: {a['file']} ({a['size_mb']} MB)")
    print(f"B: {b['file']} ({b['size_mb']} MB)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
