"""Compare two GGUF model files and report differences.

Usage:
    python scripts/model_diff.py model_a.gguf model_b.gguf
    python scripts/model_diff.py model_a.gguf model_b.gguf --json diff.json

Detects changes in chat template, metadata, tensor count, and file size.
Useful for verifying that a model hasn't been tampered with between versions.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

# Reuse the GGUF parser from the chat template extractor.
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from gguf_chat_template import read_str, skip_value
except ImportError:
    # Inline minimal GGUF string reader if the helper isn't available.
    def read_str(f):
        n = struct.unpack("<Q", f.read(8))[0]
        b = f.read(n)
        return b.decode("utf-8", "replace")

    def skip_value(f, vtype):
        if vtype == 0: f.read(1)
        elif vtype == 1: f.read(1)
        elif vtype == 2: f.read(2)
        elif vtype == 3: f.read(2)
        elif vtype == 4: f.read(4)
        elif vtype == 5: f.read(4)
        elif vtype == 6: f.read(4)
        elif vtype == 7: f.read(1)
        elif vtype == 8: read_str(f)
        elif vtype == 10: f.read(8)
        elif vtype == 11: f.read(8)
        elif vtype == 12: f.read(8)
        elif vtype == 9:
            atype = struct.unpack("<I", f.read(4))[0]
            cnt = struct.unpack("<Q", f.read(8))[0]
            for _ in range(cnt):
                skip_value(f, atype)
        else:
            raise ValueError("unknown vtype %d" % vtype)


def parse_gguf_metadata(path: Path) -> dict:
    """Extract all metadata key-value pairs from a GGUF file."""
    meta = {}
    with open(path, "rb") as f:
        magic = f.read(4)
        if magic != b"GGUF":
            raise ValueError(f"Not a GGUF file: {path}")
        ver = struct.unpack("<I", f.read(4))[0]
        n_tensors = struct.unpack("<Q", f.read(8))[0]
        n_kv = struct.unpack("<Q", f.read(8))[0]
        meta["_version"] = ver
        meta["_n_tensors"] = n_tensors
        meta["_n_kv"] = n_kv
        meta["_file_size"] = path.stat().st_size
        for _ in range(n_kv):
            key = read_str(f)
            vtype = struct.unpack("<I", f.read(4))[0]
            if vtype == 8:
                meta[key] = read_str(f)
            elif vtype in (0, 1, 2, 3, 4, 5, 6, 7, 10, 11, 12):
                sizes = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
                raw = f.read(sizes[vtype])
                meta[key] = raw.hex() if vtype not in (6,) else struct.unpack("<f", raw)[0]
            elif vtype == 9:
                atype = struct.unpack("<I", f.read(4))[0]
                cnt = struct.unpack("<Q", f.read(8))[0]
                # Store array as list of reprs (limited to first 10 for large arrays)
                vals = []
                for i in range(min(cnt, 10)):
                    if atype == 8:
                        vals.append(read_str(f))
                    else:
                        sz = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}.get(atype, 1)
                        skip_value(f, atype)
                        vals.append(f"<{atype}>")
                # Skip remaining
                for _ in range(cnt - min(cnt, 10)):
                    skip_value(f, atype)
                meta[key] = vals if cnt <= 10 else f"[array of {cnt} {atype}]"
            else:
                skip_value(f, vtype)
                meta[key] = f"<unknown type {vtype}>"
    return meta


def diff_metadata(a: dict, b: dict) -> list[dict]:
    """Compare two metadata dicts and return a list of differences."""
    diffs = []
    all_keys = sorted(set(a) | set(b))
    for key in all_keys:
        if key.startswith("_"):
            continue
        va = a.get(key, "<MISSING>")
        vb = b.get(key, "<MISSING>")
        if va != vb:
            # Truncate long values for display
            sa = str(va)[:200]
            sb = str(vb)[:200]
            diffs.append({"key": key, "a": sa, "b": sb})
    return diffs


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two GGUF model files")
    parser.add_argument("file_a", type=Path, help="First GGUF file")
    parser.add_argument("file_b", type=Path, help="Second GGUF file")
    parser.add_argument("--json", type=Path, help="Write JSON diff to file")
    parser.add_argument("--html", type=Path, help="Write HTML diff report to file")
    args = parser.parse_args()

    for p in (args.file_a, args.file_b):
        if not p.is_file():
            print(f"File not found: {p}", file=sys.stderr)
            return 2

    try:
        meta_a = parse_gguf_metadata(args.file_a)
        meta_b = parse_gguf_metadata(args.file_b)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    # Structural comparison
    print(f"\n{'='*60}")
    print(f"MODEL DIFF: {args.file_a.name} vs {args.file_b.name}")
    print(f"{'='*60}\n")

    print("STRUCTURAL:")
    print(f"  File size:    {meta_a['_file_size']:>12} vs {meta_b['_file_size']:>12}  {'DIFFERENT' if meta_a['_file_size'] != meta_b['_file_size'] else 'same'}")
    print(f"  GGUF version: {meta_a['_version']} vs {meta_b['_version']}  {'DIFFERENT' if meta_a['_version'] != meta_b['_version'] else 'same'}")
    print(f"  Tensors:      {meta_a['_n_tensors']} vs {meta_b['_n_tensors']}  {'DIFFERENT' if meta_a['_n_tensors'] != meta_b['_n_tensors'] else 'same'}")
    print(f"  KV pairs:     {meta_a['_n_kv']} vs {meta_b['_n_kv']}  {'DIFFERENT' if meta_a['_n_kv'] != meta_b['_n_kv'] else 'same'}")

    # Metadata differences
    diffs = diff_metadata(meta_a, meta_b)
    if diffs:
        print(f"\nMETADATA DIFFERENCES ({len(diffs)}):")
        for d in diffs:
            print(f"  {d['key']}:")
            print(f"    A: {d['a']}")
            print(f"    B: {d['b']}")
    else:
        print("\nMETADATA: identical")

    # Chat template comparison
    ct_a = meta_a.get("tokenizer.chat_template", "")
    ct_b = meta_b.get("tokenizer.chat_template", "")
    if ct_a != ct_b:
        print(f"\nCHAT TEMPLATE: DIFFERENT ({len(ct_a)} vs {len(ct_b)} chars)")
        # Show a simple diff
        import difflib

        lines_a = ct_a.splitlines()
        lines_b = ct_b.splitlines()
        diff = list(difflib.unified_diff(lines_a, lines_b, fromfile="A", tofile="B", lineterm=""))
        if len(diff) > 40:
            print("  (diff too large; showing first 40 lines)")
            diff = diff[:40]
        for line in diff:
            print(f"  {line}")
    else:
        print(f"\nCHAT TEMPLATE: identical ({len(ct_a)} chars)")

    # Architecture
    arch_a = meta_a.get("general.architecture", "?")
    arch_b = meta_b.get("general.architecture", "?")
    if arch_a != arch_b:
        print(f"\nARCHITECTURE: DIFFERENT ({arch_a} vs {arch_b})")
    else:
        print(f"\nARCHITECTURE: same ({arch_a})")

    # Verdict
    print(f"\n{'='*60}")
    structural_same = (
        meta_a["_n_tensors"] == meta_b["_n_tensors"]
        and meta_a["_version"] == meta_b["_version"]
        and arch_a == arch_b
    )
    template_same = ct_a == ct_b
    meta_same = len(diffs) == 0

    if structural_same and template_same and meta_same:
        print("VERDICT: Files are structurally identical (same tensors, template, metadata).")
    elif template_same and meta_same and not structural_same:
        print("VERDICT: Same template/metadata but different structure (different quantization?).")
    elif not template_same:
        print("VERDICT: CHAT TEMPLATE CHANGED — review for poisoning or trigger injection.")
    else:
        print("VERDICT: Metadata differs — review changes carefully.")
    print(f"{'='*60}\n")

    # JSON output
    if args.json:
        report = {
            "file_a": str(args.file_a),
            "file_b": str(args.file_b),
            "structural": {
                "file_size": [meta_a["_file_size"], meta_b["_file_size"]],
                "gguf_version": [meta_a["_version"], meta_b["_version"]],
                "n_tensors": [meta_a["_n_tensors"], meta_b["_n_tensors"]],
                "n_kv": [meta_a["_n_kv"], meta_b["_n_kv"]],
                "architecture": [arch_a, arch_b],
            },
            "metadata_diffs": diffs,
            "chat_template": {
                "identical": ct_a == ct_b,
                "len_a": len(ct_a),
                "len_b": len(ct_b),
            },
            "verdict": "identical" if (structural_same and template_same and meta_same) else "different",
        }
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"JSON report written to {args.json}")

    # HTML report
    if args.html:
        html = f"""<!DOCTYPE html>
<html><head><title>Model Diff Report</title>
<style>body{{font-family:sans-serif;margin:2em}} table{{border-collapse:collapse;width:100%}} th,td{{border:1px solid #ccc;padding:8px;text-align:left}} th{{background:#f0f0f0}} .diff{{font-family:monospace;white-space:pre-wrap;background:#f5f5f5;padding:1em}}</style>
</head><body>
<h1>Model Diff Report</h1>
<p><b>A:</b> {args.file_a}<br><b>B:</b> {args.file_b}</p>
<h2>Structural</h2>
<table><tr><th>Field</th><th>A</th><th>B</th><th>Status</th></tr>
<tr><td>File size</td><td>{meta_a["_file_size"]}</td><td>{meta_b["_file_size"]}</td><td>{"DIFFERENT" if meta_a["_file_size"] != meta_b["_file_size"] else "same"}</td></tr>
<tr><td>GGUF version</td><td>{meta_a["_version"]}</td><td>{meta_b["_version"]}</td><td>{"DIFFERENT" if meta_a["_version"] != meta_b["_version"] else "same"}</td></tr>
<tr><td>Tensors</td><td>{meta_a["_n_tensors"]}</td><td>{meta_b["_n_tensors"]}</td><td>{"DIFFERENT" if meta_a["_n_tensors"] != meta_b["_n_tensors"] else "same"}</td></tr>
<tr><td>Architecture</td><td>{arch_a}</td><td>{arch_b}</td><td>{"DIFFERENT" if arch_a != arch_b else "same"}</td></tr>
</table>
<h2>Chat Template</h2>
<p>{"Identical" if ct_a == ct_b else f"Different ({len(ct_a)} vs {len(ct_b)} chars)"}</p>
<h2>Metadata Differences ({len(diffs)})</h2>
<table><tr><th>Key</th><th>A</th><th>B</th></tr>
{"".join(f"<tr><td>{d['key']}</td><td>{d['a'][:100]}</td><td>{d['b'][:100]}</td></tr>" for d in diffs)}
</table>
</body></html>"""
        args.html.write_text(html, encoding="utf-8")
        print(f"HTML report written to {args.html}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
