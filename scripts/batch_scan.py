"""Batch scan a directory of model files with Malspark + gguf-radar + modelscan.

Usage:
    python scripts/batch_scan.py ./models/
    python scripts/batch_scan.py ./models/ --json report.json
    python scripts/batch_scan.py ./models/ --quarantine ./quarantine/
    python scripts/batch_scan.py ./models/ --quarantine ./quarantine/ --dry-run
    python scripts/batch_scan.py ./models/ --html report.html
    python scripts/batch_scan.py ./models/ --baseline --skip-unchanged

Scans every file, runs the appropriate intake gate, and prints a summary.
Selected verdicts can be moved to a quarantine directory; every move is
recorded in a manifest with the original path, SHA-256, verdict, and timestamps.
An optional self-contained HTML report carries the same results and quarantine
details for a non-technical reader.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

MODEL_EXTENSIONS = {
    ".gguf", ".pkl", ".pickle", ".pt", ".pth", ".h5", ".keras",
    ".joblib", ".onnx", ".safetensors", ".bin",
}
MODELSCAN_EXTENSIONS = {
    ".pkl", ".pickle", ".pt", ".pth", ".h5", ".keras",
    ".joblib", ".onnx", ".safetensors", ".bin",
}
VERDICT_ICONS = {
    "CLEAN": "OK",
    "MALICIOUS": "BAD",
    "SUSPICIOUS": "WARN",
    "ISSUES": "WARN",
    "ERROR": "ERR",
    "SKIP": "SKIP",
    "KNOWN-FP": "FP",
    "CHANGED": "CHG",
}
DEFAULT_QUARANTINE_VERDICTS = ("MALICIOUS", "SUSPICIOUS", "ISSUES")
KNOWN_VERDICTS = {
    "CLEAN", "MALICIOUS", "SUSPICIOUS", "ISSUES", "ERROR", "SKIP", "UNKNOWN",
    "KNOWN-FP", "CHANGED",
}
MANIFEST_NAME = "quarantine-manifest.json"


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
                result["detail"] = output.strip()[-500:]
            except (OSError, subprocess.TimeoutExpired) as exc:
                result["verdict"] = "ERROR"
                result["detail"] = str(exc)
        else:
            result["verdict"] = "SKIP"
            result["detail"] = "gguf-radar not found"
    elif suffix in MODELSCAN_EXTENSIONS:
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
                result["detail"] = output.strip()[-500:]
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


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """SHA-256 of a file, read in blocks so a large model is not held in memory."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _destination(
    quarantine_dir: Path,
    source: Path,
    digest: str,
    *,
    create: bool,
    avoid: set[Path] | None = None,
) -> Path:
    """A collision-safe destination named from the timestamp, hash, and file name."""
    if create:
        quarantine_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    candidate = quarantine_dir / f"{stamp}-{digest[:12]}-{source.name}"
    counter = 1
    while candidate.exists() or (avoid is not None and candidate in avoid):
        candidate = quarantine_dir / f"{stamp}-{digest[:12]}-{counter}-{source.name}"
        counter += 1
    return candidate


def _load_manifest(path: Path) -> dict:
    if not path.is_file():
        return {"version": 1, "entries": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": 1, "entries": []}
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        return {"version": 1, "entries": []}
    return data


def _write_manifest(path: Path, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def quarantine_results(
    results: list[dict],
    quarantine_dir: Path,
    *,
    verdicts: set[str] | None = None,
    manifest_path: Path | None = None,
    dry_run: bool = False,
) -> dict:
    """Move selected results to quarantine and append them to a manifest.

    The move is collision-safe: the destination includes a timestamp and a
    SHA-256 prefix, and a counter is added if that name already exists. The
    manifest is updated after each successful move, so a later failure does
    not lose the record of an earlier one. ``dry_run`` reports the planned
    destinations without moving anything or creating a manifest.
    """
    selected = {value.upper() for value in (verdicts or DEFAULT_QUARANTINE_VERDICTS)}
    manifest_path = manifest_path or (quarantine_dir / MANIFEST_NAME)
    manifest = _load_manifest(manifest_path)
    entries = manifest.setdefault("entries", [])
    moved = 0
    skipped = 0
    planned: set[Path] = set()

    for result in results:
        verdict = str(result.get("verdict", "")).upper()
        if verdict not in selected:
            continue
        source = Path(str(result.get("file", ""))).resolve()
        if not source.is_file():
            result["quarantine_error"] = "source file no longer exists"
            skipped += 1
            continue
        try:
            digest = str(result.get("sha256") or sha256_file(source))
            size = source.stat().st_size
        except OSError as exc:
            result["quarantine_error"] = str(exc)
            skipped += 1
            continue

        result["sha256"] = digest
        result["size"] = size
        destination = _destination(
            quarantine_dir,
            source,
            digest,
            create=not dry_run,
            avoid=planned,
        )
        planned.add(destination)

        if dry_run:
            result["quarantine_dry_run"] = True
            result["quarantine_target"] = str(destination)
            moved += 1
            continue

        try:
            shutil.move(str(source), str(destination))
        except OSError as exc:
            result["quarantine_error"] = str(exc)
            skipped += 1
            continue

        entries.append(
            {
                "original_path": str(source),
                "quarantined_path": str(destination),
                "sha256": digest,
                "size": size,
                "verdict": verdict,
                "detail": result.get("detail", ""),
                "quarantined_at": _utc_now(),
            }
        )
        result["quarantined_path"] = str(destination)
        moved += 1
        _write_manifest(manifest_path, manifest)

    return {
        "moved": moved,
        "skipped": skipped,
        "manifest": str(manifest_path) if moved and not dry_run else None,
        "entries": entries,
        "dry_run": dry_run,
    }


_HTML_STYLE = """
body { font-family: system-ui, -apple-system, Segoe UI, sans-serif; margin: 2rem; color: #1f2328; }
h1 { margin-bottom: 0.25rem; }
.meta { color: #57606a; margin-bottom: 1.5rem; }
.summary { display: flex; gap: 1rem; flex-wrap: wrap; margin-bottom: 1.5rem; }
.card { border: 1px solid #d0d7de; border-radius: 8px; padding: 0.75rem 1rem; min-width: 8rem; }
.card strong { display: block; font-size: 1.5rem; }
table { border-collapse: collapse; width: 100%; margin-bottom: 1.5rem; }
th, td { border: 1px solid #d0d7de; padding: 0.5rem 0.65rem;
  text-align: left; vertical-align: top; }
th { background: #f6f8fa; }
code { font-size: 0.85rem; word-break: break-all; }
.verdict-clean { color: #1a7f37; font-weight: 600; }
.verdict-malicious, .verdict-issues { color: #cf222e; font-weight: 600; }
.verdict-suspicious, .verdict-error { color: #9a6700; font-weight: 600; }
.verdict-skip, .verdict-unknown { color: #57606a; }
.empty { color: #57606a; font-style: italic; }
"""


def _verdict_class(verdict: str) -> str:
    key = "".join(ch for ch in verdict.lower() if ch.isalnum())
    return f"verdict-{key or 'unknown'}"


def render_html(
    results: list[dict],
    *,
    directory: Path,
    quarantine_info: dict | None = None,
) -> str:
    """A self-contained HTML report with every dynamic value escaped."""
    from collections import Counter

    counts = Counter(str(result.get("verdict", "UNKNOWN")) for result in results)
    generated = _utc_now()
    cards = "".join(
        f'<div class="card"><span>{html.escape(verdict)}</span>'
        f"<strong>{count}</strong></div>"
        for verdict, count in sorted(counts.items())
    )

    rows = []
    for result in results:
        file_name = html.escape(Path(str(result.get("file", ""))).name)
        verdict = html.escape(str(result.get("verdict", "UNKNOWN")))
        detail = html.escape(str(result.get("detail", ""))[:500])
        sha = html.escape(str(result.get("sha256", "")))
        quarantined = html.escape(str(result.get("quarantined_path", "")))
        target = html.escape(str(result.get("quarantine_target", "")))
        if not quarantined and target:
            quarantined = f"{target} (dry run)"
        rows.append(
            "<tr>"
            f"<td>{file_name}</td>"
            f'<td class="{_verdict_class(str(result.get("verdict", "")))}">{verdict}</td>'
            f"<td><code>{sha}</code></td>"
            f"<td><code>{quarantined}</code></td>"
            f"<td>{detail}</td>"
            "</tr>"
        )
    table = (
        "<table><thead><tr><th>File</th><th>Verdict</th><th>SHA-256</th>"
        "<th>Quarantined path</th><th>Detail</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )

    quarantine_section = ""
    if quarantine_info:
        manifest = html.escape(str(quarantine_info.get("manifest") or ""))
        moved = int(quarantine_info.get("moved", 0))
        skipped = int(quarantine_info.get("skipped", 0))
        mode = "dry run" if quarantine_info.get("dry_run") else "moved"
        quarantine_section = (
            "<h2>Quarantine</h2>"
            f"<p>{moved} file(s) {html.escape(mode)}; {skipped} skipped.</p>"
            + (f"<p>Manifest: <code>{manifest}</code></p>" if manifest else "")
        )
        entries = quarantine_info.get("entries") or []
        if entries:
            entry_rows = "".join(
                "<tr>"
                f"<td><code>{html.escape(str(entry.get('original_path', '')))}</code></td>"
                f"<td><code>{html.escape(str(entry.get('quarantined_path', '')))}</code></td>"
                f"<td><code>{html.escape(str(entry.get('sha256', '')))}</code></td>"
                f"<td>{html.escape(str(entry.get('verdict', '')))}</td>"
                f"<td>{html.escape(str(entry.get('quarantined_at', '')))}</td>"
                "</tr>"
                for entry in entries
            )
            quarantine_section += (
                "<table><thead><tr><th>Original</th><th>Quarantined</th><th>SHA-256</th>"
                "<th>Verdict</th><th>When</th></tr></thead><tbody>"
                + entry_rows
                + "</tbody></table>"
            )

    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>Malspark batch scan - {html.escape(str(directory))}</title>"
        f"<style>{_HTML_STYLE}</style></head><body>"
        "<h1>Malspark batch scan</h1>"
        f'<p class="meta">Directory: <code>{html.escape(str(directory))}</code>'
        f" &middot; Generated: {html.escape(generated)}</p>"
        f'<div class="summary">{cards or "<span class=\"empty\">No files scanned.</span>"}</div>'
        f"{table}"
        f"{quarantine_section}"
        "<p class=\"meta\">Heuristic scan results are not a safety proof. "
        "Do not use a model that failed the canary with <code>--auto-approve</code>.</p>"
        "</body></html>"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch scan model files")
    parser.add_argument("directory", type=Path, help="Directory to scan")
    parser.add_argument("--json", type=Path, help="Write JSON report to file")
    parser.add_argument("--html", type=Path, help="Write a self-contained HTML report")
    parser.add_argument(
        "--quarantine",
        type=Path,
        default=Path("quarantine"),
        help="Move selected files here (default: ./quarantine/)",
    )
    parser.add_argument(
        "--no-quarantine",
        action="store_true",
        help="Disable auto-quarantine",
    )
    parser.add_argument(
        "--quarantine-verdicts",
        default=",".join(DEFAULT_QUARANTINE_VERDICTS),
        help="Comma-separated verdicts to quarantine (default: %(default)s)",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        help="Quarantine manifest path (default: DIR/quarantine-manifest.json)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show planned moves without moving anything",
    )
    parser.add_argument("--extensions", nargs="*", help="File extensions to scan")
    parser.add_argument(
        "--baseline",
        nargs="?",
        const=Path(".malspark-baseline.json"),
        default=None,
        type=Path,
        help="Track hashes/verdicts in a JSON baseline (default: .malspark-baseline.json)",
    )
    parser.add_argument(
        "--skip-unchanged",
        action="store_true",
        help="Do not rescan files unchanged since their last clean scan (needs --baseline)",
    )
    args = parser.parse_args()

    if args.skip_unchanged and args.baseline is None:
        parser.error("--skip-unchanged requires --baseline")

    baseline = None
    if args.baseline is not None:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from model_baseline import apply as baseline_apply
        from model_baseline import cached_clean
        from model_baseline import load as load_baseline
        from model_baseline import save as save_baseline

        baseline = load_baseline(args.baseline)

    if not args.directory.is_dir():
        print(f"Not a directory: {args.directory}", file=sys.stderr)
        return 2

    selected_verdicts = {
        value.strip().upper()
        for value in args.quarantine_verdicts.split(",")
        if value.strip()
    }
    unknown = selected_verdicts - KNOWN_VERDICTS
    if unknown:
        parser.error(f"unknown quarantine verdict(s): {', '.join(sorted(unknown))}")

    exts = set(args.extensions) if args.extensions else MODEL_EXTENSIONS
    quarantine_root = args.quarantine.resolve() if not args.no_quarantine else None
    files = sorted(
        p for p in args.directory.rglob("*")
        if p.is_file()
        and p.suffix.lower() in exts
        and (quarantine_root is None or quarantine_root not in p.resolve().parents)
    )

    if not files:
        print("No model files found.")
        return 0

    print(f"Scanning {len(files)} file(s)...\n")
    results = []
    for f in files:
        digest = sha256_file(f) if baseline is not None else ""
        if baseline is not None and args.skip_unchanged and cached_clean(baseline, f, digest):
            r = {
                "file": str(f),
                "verdict": "CLEAN",
                "detail": "cached: unchanged since last clean scan",
                "sha256": digest,
                "cached": True,
            }
        else:
            r = scan_one(f)
            if baseline is not None:
                r["sha256"] = digest
                verdict, notes = baseline_apply(
                    baseline, f, digest, r["verdict"], r["detail"], update=True
                )
                r["verdict"] = verdict
                if notes:
                    r["baseline_notes"] = notes
                    r["detail"] = (r["detail"] + " | " + " | ".join(notes)).strip()
        results.append(r)
        icon = VERDICT_ICONS.get(r["verdict"], "?")
        print(f"  [{icon}] {r['verdict']:12s} {f.name}")

    if baseline is not None:
        save_baseline(args.baseline, baseline)
        print(f"\nBaseline updated: {args.baseline}")

    # Summary
    from collections import Counter

    counts = Counter(r["verdict"] for r in results)
    print(f"\nSummary: {dict(counts)}")

    # Quarantine (auto by default; --no-quarantine disables it)
    quarantine_info = None
    if not args.no_quarantine:
        quarantine_info = quarantine_results(
            results,
            args.quarantine,
            verdicts=selected_verdicts,
            manifest_path=args.manifest,
            dry_run=args.dry_run,
        )
        if quarantine_info["moved"]:
            verb = "Would quarantine" if args.dry_run else "Quarantined"
            print(f"\n{verb} {quarantine_info['moved']} file(s)")
            if quarantine_info["manifest"]:
                print(f"Manifest: {quarantine_info['manifest']}")
            for r in results:
                if r.get("quarantined_path"):
                    print(f"  {Path(r['file']).name} -> {r['quarantined_path']}")
                elif r.get("quarantine_target"):
                    print(f"  {Path(r['file']).name} -> {r['quarantine_target']} (dry run)")
        else:
            print("\nNo files quarantined (all clean).")
        if quarantine_info["skipped"]:
            print(f"Quarantine skipped {quarantine_info['skipped']} file(s); see results")

    # JSON report
    if args.json:
        args.json.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"\nReport written to {args.json}")

    # HTML report
    if args.html:
        args.html.write_text(
            render_html(results, directory=args.directory, quarantine_info=quarantine_info),
            encoding="utf-8",
        )
        print(f"HTML report written to {args.html}")

    # Exit code: 1 if any malicious/suspicious/issues found
    bad = sum(1 for r in results if r["verdict"] in ("MALICIOUS", "SUSPICIOUS", "ISSUES"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
