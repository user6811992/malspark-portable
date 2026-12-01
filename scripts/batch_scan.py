"""Batch scan a directory of model files with Malspark + gguf-radar + modelscan.

Usage:
    python scripts/batch_scan.py ./models/
    python scripts/batch_scan.py ./models/ --json report.json
    python scripts/batch_scan.py ./models/ --quarantine ./quarantine/

Scans every file, runs the appropriate intake gate, and prints a summary.
Malicious files can be moved to a quarantine directory.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

MODEL_EXTENSIONS = {
    ".gguf", ".pkl", ".pickle", ".pt", ".pth", ".h5", ".keras",
    ".joblib", ".onnx", ".safetensors", ".bin",
}


def find_tool(name: str, env_var: str) -> str | None:
    import os

    env = os.environ.get(env_var)
    if env and Path(env).is_file():
        return env
    import shutil as _sh

    return _sh.which(name)


def scan_one(path: Path) -> dict:
    """Scan a single file. Returns a result dict."""
    result = {"file": str(path), "verdict": "UNKNOWN", "detail": ""}
    suffix = path.suffix.lower()

    if suffix == ".gguf":
        radar = find_tool("gguf-radar", "GGUF_RADAR_PATH")
        if radar:
            try:
                r = subprocess.run(
                    [radar, "scan", str(path)],
                    capture_output=True, text=True, timeout=300,
                )
                output = (r.stdout or "") + (r.stderr or "")
                import re

                verdicts = re.findall(r"\[(CLEAN|SUSPICIOUS|MALICIOUS)\]", output, re.IGNORECASE)
                if verdicts:
                    if "MALICIOUS" in [v.upper() for v in verdicts]:
                        result["verdict"] = "MALICIOUS"
                    elif "SUSPICIOUS" in [v.upper() for v in verdicts]:
                        result["verdict"] = "SUSPICIOUS"
                    else:
                        result["verdict"] = "CLEAN"
                else:
                    result["verdict"] = "ERROR"
                    result["detail"] = "no verdict parsed"
                result["detail"] = output.strip()[-200:]
            except (OSError, subprocess.TimeoutExpired) as exc:
                result["verdict"] = "ERROR"
                result["detail"] = str(exc)
        else:
            result["verdict"] = "SKIP"
            result["detail"] = "gguf-radar not found"
    elif suffix in {".pkl", ".pickle", ".pt", ".pth", ".h5", ".keras", ".joblib", ".onnx", ".safetensors", ".bin"}:
        scanner = find_tool("modelscan", "MODELSCAN_PATH")
        if scanner:
            try:
                r = subprocess.run(
                    [scanner, "-p", str(path), "--reporting-format", "json"],
                    capture_output=True, text=True, timeout=300,
                    encoding="utf-8", errors="replace",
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
                        result["verdict"] = "ISSUES"
                    else:
                        result["verdict"] = "CLEAN"
                except json.JSONDecodeError:
                    result["verdict"] = "ERROR"
                    result["detail"] = "unparseable output"
                result["detail"] = output.strip()[-200:]
            except (OSError, subprocess.TimeoutExpired) as exc:
                result["verdict"] = "ERROR"
                result["detail"] = str(exc)
        else:
            result["verdict"] = "SKIP"
            result["detail"] = "modelscan not found"
    else:
        result["verdict"] = "SKIP"
        result["detail"] = "not a model file"

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch scan model files")
    parser.add_argument("directory", type=Path, help="Directory to scan")
    parser.add_argument("--json", type=Path, help="Write JSON report to file")
    parser.add_argument("--html", type=Path, help="Write HTML report to file")
    parser.add_argument("--quarantine", type=Path, default=Path("quarantine"), help="Move malicious/suspicious files here (default: ./quarantine/)")
    parser.add_argument("--no-quarantine", action="store_true", help="Disable auto-quarantine")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be quarantined without moving files")
    parser.add_argument("--extensions", nargs="*", help="File extensions to scan")
    args = parser.parse_args()

    if not args.directory.is_dir():
        print(f"Not a directory: {args.directory}", file=sys.stderr)
        return 2

    exts = set(args.extensions) if args.extensions else MODEL_EXTENSIONS
    files = sorted(
        p for p in args.directory.rglob("*")
        if p.is_file() and p.suffix.lower() in exts
    )

    if not files:
        print("No model files found.")
        return 0

    print(f"Scanning {len(files)} file(s)...\n")
    results = []
    for f in files:
        r = scan_one(f)
        results.append(r)
        icon = {"CLEAN": "OK", "MALICIOUS": "BAD", "SUSPICIOUS": "WARN", "ISSUES": "WARN", "ERROR": "ERR", "SKIP": "SKIP"}.get(r["verdict"], "?")
        print(f"  [{icon}] {r['verdict']:12s} {f.name}")

    # Summary
    from collections import Counter

    counts = Counter(r["verdict"] for r in results)
    print(f"\nSummary: {dict(counts)}")

    # Quarantine (auto by default)
    if not args.no_quarantine:
        quarantined = 0
        bad_results = [r for r in results if r["verdict"] in ("MALICIOUS", "SUSPICIOUS", "ISSUES")]
        if args.dry_run:
            if bad_results:
                print(f"\n[DRY RUN] Would quarantine {len(bad_results)} file(s) to {args.quarantine}/:")
                for r in bad_results:
                    print(f"  {Path(r['file']).name} ({r['verdict']})")
            else:
                print("\n[DRY RUN] No files would be quarantined (all clean).")
        else:
            quarantine_log = args.quarantine / "quarantine_log.json"
            log_entries = []
            if quarantine_log.is_file():
                try:
                    log_entries = json.loads(quarantine_log.read_text())
                except (json.JSONDecodeError, OSError):
                    log_entries = []
            for r in bad_results:
                src = Path(r["file"])
                dst = args.quarantine / src.name
                args.quarantine.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst))
                quarantined += 1
                print(f"  Quarantined: {src.name} -> {dst}")
                log_entries.append({
                    "file": str(src),
                    "quarantined_to": str(dst),
                    "verdict": r["verdict"],
                    "detail": r["detail"][:200],
                    "timestamp": __import__("datetime").datetime.now().isoformat(),
                })
            if quarantined:
                print(f"\nAuto-quarantined {quarantined} file(s) to {args.quarantine}/")
                quarantine_log.write_text(json.dumps(log_entries, indent=2), encoding="utf-8")
                print(f"Quarantine log: {quarantine_log}")
            else:
                print("\nNo files quarantined (all clean).")

    # JSON report
    if args.json:
        args.json.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"\nReport written to {args.json}")

    # HTML report
    if args.html:
        rows = ""
        for r in results:
            color = {"CLEAN": "green", "MALICIOUS": "red", "SUSPICIOUS": "orange", "ISSUES": "orange", "ERROR": "gray", "SKIP": "gray"}.get(r["verdict"], "gray")
            rows += f'<tr><td>{r["file"]}</td><td style="color:{color};font-weight:bold">{r["verdict"]}</td><td>{r["detail"][:100]}</td></tr>\n'
        html = f"""<!DOCTYPE html>
<html><head><title>Batch Scan Report</title>
<style>body{{font-family:sans-serif;margin:2em}} table{{border-collapse:collapse;width:100%}} th,td{{border:1px solid #ccc;padding:8px;text-align:left}} th{{background:#f0f0f0}}</style>
</head><body>
<h1>Batch Scan Report</h1>
<p>Scanned {len(results)} file(s). Summary: {dict(counts)}</p>
<table><tr><th>File</th><th>Verdict</th><th>Detail</th></tr>
{rows}</table>
</body></html>"""
        args.html.write_text(html, encoding="utf-8")
        print(f"HTML report written to {args.html}")

    # Exit code: 1 if any malicious/suspicious/issues found
    bad = sum(1 for r in results if r["verdict"] in ("MALICIOUS", "SUSPICIOUS", "ISSUES"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
