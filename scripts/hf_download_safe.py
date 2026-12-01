"""Safe HuggingFace model downloader: check provenance before downloading.

Usage:
    python scripts/hf_download_safe.py meta-llama/Llama-3.2-1B-Instruct
    python scripts/hf_download_safe.py meta-llama/Llama-3.2-1B-Instruct --min-score 60
    python scripts/hf_download_safe.py meta-llama/Llama-3.2-1B-Instruct --output ./models/
    python scripts/hf_download_safe.py meta-llama/Llama-3.2-1B-Instruct --dry-run

Checks provenance score before downloading. Blocks if score < threshold.
Downloads .gguf files by default, or all files with --all.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

try:
    from huggingface_hub import hf_hub_download, list_repo_files
except ImportError:
    print("huggingface_hub not installed. Install with: uv pip install huggingface_hub")
    sys.exit(1)


def check_provenance(model_id: str, min_score: int) -> tuple[bool, dict]:
    """Run hf_provenance.py and return (passed, result)."""
    script = Path(__file__).parent / "hf_provenance.py"
    try:
        r = subprocess.run(
            [sys.executable, str(script), model_id, "--json"],
            capture_output=True, text=True, timeout=60,
        )
        data = json.loads(r.stdout or "{}")
        score = data.get("score", 0)
        risk = data.get("risk", "HIGH")
        passed = score >= min_score
        return passed, data
    except (json.JSONDecodeError, OSError, subprocess.TimeoutExpired) as exc:
        return False, {"error": str(exc)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Safe HuggingFace model downloader")
    parser.add_argument("model_id", help="HuggingFace model ID (e.g., meta-llama/Llama-3.2-1B-Instruct)")
    parser.add_argument("--min-score", type=int, default=50, help="Minimum provenance score to allow download (default: 50)")
    parser.add_argument("--output", type=Path, default=Path("."), help="Output directory")
    parser.add_argument("--dry-run", action="store_true", help="Check provenance only, don't download")
    parser.add_argument("--all", action="store_true", help="Download all files, not just .gguf")
    parser.add_argument("--pattern", default="*.gguf", help="File pattern to download (default: *.gguf)")
    args = parser.parse_args()

    print(f"Checking provenance for {args.model_id}...")
    passed, prov = check_provenance(args.model_id, args.min_score)

    score = prov.get("score", 0)
    risk = prov.get("risk", "UNKNOWN")
    print(f"  Provenance score: {score}/100 ({risk} risk)")

    if "error" in prov:
        print(f"  Error: {prov['error']}")

    if not passed:
        print(f"\n[BLOCKED] Score {score} < minimum {args.min_score}. Download refused.")
        print("Use --min-score 0 to override (not recommended).")
        return 1

    print(f"\n[PASSED] Score {score} >= {args.min_score}. Proceeding with download...")

    if args.dry_run:
        print("Dry run — no files downloaded.")
        try:
            files = list_repo_files(args.model_id)
            gguf_files = [f for f in files if f.endswith(".gguf")] if not args.all else files
            print(f"  Would download {len(gguf_files)} file(s):")
            for f in gguf_files[:10]:
                print(f"    {f}")
            if len(gguf_files) > 10:
                print(f"    ... and {len(gguf_files) - 10} more")
        except Exception as exc:
            print(f"  Could not list files: {exc}")
        return 0

    # Download
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        files = list_repo_files(args.model_id)
    except Exception as exc:
        print(f"Error listing files: {exc}", file=sys.stderr)
        return 2

    if args.all:
        to_download = files
    else:
        to_download = [f for f in files if Path(f).match(args.pattern)]

    if not to_download:
        print("No matching files found.")
        return 0

    print(f"Downloading {len(to_download)} file(s) to {args.output}...")
    for f in to_download:
        try:
            path = hf_hub_download(repo_id=args.model_id, filename=f, local_dir=str(args.output))
            print(f"  Downloaded: {f} -> {path}")
        except Exception as exc:
            print(f"  Failed: {f} — {exc}", file=sys.stderr)

    print("\nDownload complete. Run gguf-radar to verify:")
    print(f"  gguf-radar scan {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
