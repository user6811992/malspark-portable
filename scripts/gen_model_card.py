"""Generate a model card (README) for a scanned model file.

Usage:
    python scripts/gen_model_card.py model.gguf --output MODEL_CARD.md
    python scripts/gen_model_card.py model.gguf --hf-model-id meta-llama/Llama-3.2-1B-Instruct

Extracts metadata from GGUF and combines with HF provenance (if available)
to produce a Markdown model card.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def extract_gguf_meta(path: Path) -> dict:
    """Extract key metadata from a GGUF file."""
    import struct

    meta = {"_file": str(path), "_size_mb": round(path.stat().st_size / (1024 * 1024), 1)}
    try:
        with open(path, "rb") as f:
            magic = f.read(4)
            if magic != b"GGUF":
                return meta
            struct.unpack("<I", f.read(4))  # version
            n_tensors = struct.unpack("<Q", f.read(8))[0]
            n_kv = struct.unpack("<Q", f.read(8))[0]
            meta["_n_tensors"] = n_tensors

            def read_str():
                n = struct.unpack("<Q", f.read(8))[0]
                return f.read(n).decode("utf-8", "replace")

            def skip_value(vt):
                if vt in (0, 1):
                    f.read(1)
                elif vt in (2, 3):
                    f.read(2)
                elif vt in (4, 5, 6):
                    f.read(4)
                elif vt == 7:
                    f.read(1)
                elif vt == 8:
                    read_str()
                elif vt in (10, 11, 12):
                    f.read(8)
                elif vt == 9:
                    at = struct.unpack("<I", f.read(4))[0]
                    c = struct.unpack("<Q", f.read(8))[0]
                    for _ in range(c):
                        skip_value(at)

            for _ in range(n_kv):
                key = read_str()
                vtype = struct.unpack("<I", f.read(4))[0]
                if vtype == 8:
                    val = read_str()
                    if key in ("general.name", "general.architecture", "general.license", "general.author"):
                        meta[key] = val
                    elif key == "general.description":
                        meta[key] = val[:500]
                else:
                    skip_value(vtype)
    except Exception as exc:
        meta["_error"] = str(exc)
    return meta


def get_hf_provenance(model_id: str) -> dict | None:
    """Fetch HF provenance if hf_provenance.py is available."""
    script = ROOT / "scripts" / "hf_provenance.py"
    if not script.is_file():
        return None
    try:
        result = subprocess.run(
            [sys.executable, str(script), model_id, "--json"],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            return json.loads(result.stdout or "{}")
    except Exception:
        pass
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a model card")
    parser.add_argument("path", type=Path, help="Path to a GGUF model file")
    parser.add_argument("--output", "-o", type=Path, help="Output Markdown file")
    parser.add_argument("--hf-model-id", help="HuggingFace model ID for provenance")
    args = parser.parse_args()

    if not args.path.is_file():
        print(f"File not found: {args.path}", file=sys.stderr)
        return 2

    meta = extract_gguf_meta(args.path)
    hf = get_hf_provenance(args.hf_model_id) if args.hf_model_id else None

    lines = [
        f"# Model Card: {meta.get('general.name', args.path.stem)}",
        "",
        "## File Info",
        f"- **File**: `{args.path.name}`",
        f"- **Size**: {meta.get('_size_mb', '?')} MB",
        f"- **Architecture**: {meta.get('general.architecture', 'unknown')}",
        f"- **License**: {meta.get('general.license', 'unknown')}",
        f"- **Author**: {meta.get('general.author', 'unknown')}",
        f"- **Tensors**: {meta.get('_n_tensors', '?')}",
        "",
    ]

    if meta.get("general.description"):
        lines += ["## Description", meta["general.description"], ""]

    if hf:
        lines += [
            "## HuggingFace Provenance",
            f"- **Model ID**: {args.hf_model_id}",
            f"- **Score**: {hf.get('score', '?')}/100 ({hf.get('risk', '?')} risk)",
            f"- **Downloads**: {hf.get('details', {}).get('downloads', '?')}",
            "",
        ]

    lines += [
        "## Security",
        "- Scanned with gguf-radar: see intake gate results.",
        "- Use `malspark scan` for full analysis.",
        "",
    ]

    content = "\n".join(lines)
    if args.output:
        args.output.write_text(content, encoding="utf-8")
        print(f"Model card written to {args.output}")
    else:
        print(content)

    return 0


if __name__ == "__main__":
    sys.exit(main())
