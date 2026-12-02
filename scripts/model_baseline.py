"""Known-good model baseline + hash-locked false-positive allowlist.

One JSON state file records, per absolute file path, the last SHA-256 and
verdict. A second section downgrades a verdict to KNOWN-FP only when both the
hash and the triggering rule match. Heuristic scans are never a safety proof;
this file is convenience state, not trust.

Usage:
    python scripts/model_baseline.py show
    python scripts/model_baseline.py allow --sha <sha256> --rule <rule> --reason <why>
    python scripts/model_baseline.py seed --report scan.json --baseline <dir>
    python scripts/model_baseline.py forget --path <path>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

DEFAULT_BASELINE = Path(".malspark-baseline.json")
KNOWN_FP = "KNOWN-FP"
BAD_VERDICTS = ("SUSPICIOUS", "MALICIOUS", "ISSUES")


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def empty_baseline() -> dict:
    return {"version": 1, "updated_at": None, "files": {}, "allowlist": {}}


def load(path: Path = DEFAULT_BASELINE) -> dict:
    if not path.is_file():
        return empty_baseline()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty_baseline()
    if not isinstance(data, dict):
        return empty_baseline()
    for key, fallback in (("files", {}), ("allowlist", {})):
        if not isinstance(data.get(key), dict):
            data[key] = fallback
    return data


def save(path: Path, data: dict) -> None:
    data["version"] = 1
    data["updated_at"] = utc_now()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def file_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def cached_clean(data: dict, path: Path, digest: str) -> bool:
    """True when this exact hash was the last verdict recorded for this path."""
    previous = data.get("files", {}).get(str(path.resolve()))
    return (
        isinstance(previous, dict)
        and previous.get("verdict") == "CLEAN"
        and previous.get("sha256") == digest
    )


def fp_entry(data: dict, digest: str, detail: str) -> dict | None:
    """Return the allowlist entry if both this hash and rule are listed."""
    entry = data.get("allowlist", {}).get(digest)
    if not isinstance(entry, dict):
        return None
    rule = str(entry.get("rule", ""))
    if rule and rule.lower() in detail.lower():
        return entry
    return None


def apply(
    data: dict,
    path: Path,
    digest: str,
    verdict: str,
    detail: str,
    *,
    update: bool = False,
) -> tuple[str, list[str]]:
    """Return (verdict, notes) after the allowlist and changed-hash review."""
    notes: list[str] = []
    fp = fp_entry(data, digest, detail) if verdict in BAD_VERDICTS else None
    if fp:
        notes.append(f"known false positive: {fp.get('rule')} - {fp.get('reason', '')}")
        verdict = KNOWN_FP
    elif verdict == "CLEAN":
        previous = data.get("files", {}).get(str(path.resolve()))
        if (
            isinstance(previous, dict)
            and previous.get("verdict") == "CLEAN"
            and previous.get("sha256") != digest
        ):
            verdict = "CHANGED"
            notes.append("was clean under a different hash - review before use")

    if update:
        data.setdefault("files", {})[str(path.resolve())] = {
            "sha256": digest,
            "verdict": verdict,
            "scanned_at": utc_now(),
        }
    return verdict, notes


def main() -> int:
    parser = argparse.ArgumentParser(description="Model baseline and false-positive allowlist")
    sub = parser.add_subparsers(dest="command", required=True)

    show = sub.add_parser("show", help="Show baseline state")
    show.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)

    allow = sub.add_parser("allow", help="Allow a known false positive by hash + rule")
    allow.add_argument("--sha", required=True, help="SHA-256 of the model")
    allow.add_argument("--rule", required=True, help="Rule/signal matched in the scan detail")
    allow.add_argument("--reason", required=True, help="Why this is a false positive")
    allow.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)

    seed = sub.add_parser("seed", help="Seed baseline from a batch-scan JSON report")
    seed.add_argument("--report", type=Path, required=True)
    seed.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    seed.add_argument("--directory", type=Path, help="Restrict to files under this directory")

    forget = sub.add_parser("forget", help="Remove a path from the baseline")
    forget.add_argument("--path", required=True)
    forget.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)

    args = parser.parse_args()
    data = load(args.baseline)

    if args.command == "show":
        print(json.dumps(data, indent=2))
    elif args.command == "allow":
        digest = args.sha.strip().lower()
        if len(digest) != 64:
            print("SHA-256 must be 64 hex characters", file=sys.stderr)
            return 2
        data.setdefault("allowlist", {})[digest] = {
            "rule": args.rule,
            "reason": args.reason,
            "added_at": utc_now(),
        }
        save(args.baseline, data)
        print(f"Allowed {args.rule} for {digest[:12]}")
    elif args.command == "seed":
        try:
            results = json.loads(args.report.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Bad report: {exc}", file=sys.stderr)
            return 2
        count = 0
        for result in results:
            digest = str(result.get("sha256", ""))
            verdict = str(result.get("verdict", ""))
            if len(digest) != 64 or verdict not in ("CLEAN", KNOWN_FP):
                continue
            path = Path(str(result.get("file", ""))).resolve()
            if args.directory and args.directory.resolve() not in path.parents:
                continue
            data.setdefault("files", {})[str(path)] = {
                "sha256": digest,
                "verdict": verdict,
                "scanned_at": utc_now(),
            }
            count += 1
        save(args.baseline, data)
        print(f"Seeded {count} entr(y|ies) into {args.baseline}")
    elif args.command == "forget":
        key = str(Path(args.path).resolve())
        data.get("files", {}).pop(key, None)
        save(args.baseline, data)
        print(f"Forgot {key}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
