"""Compare our fork with upstream for selective porting.

Usage:
    python scripts/upstream_diff.py
    python scripts/upstream_diff.py --path src/malspark/cli.py
    python scripts/upstream_diff.py --summary
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str]) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    return result.stdout + result.stderr


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare fork with upstream")
    parser.add_argument("--path", help="Specific file to compare")
    parser.add_argument("--summary", action="store_true", help="Show summary only")
    args = parser.parse_args()

    # Check if upstream remote exists
    remotes = run(["git", "remote", "-v"])
    if "upstream" not in remotes:
        print("No upstream remote configured.")
        print("Add with: git remote add upstream https://github.com/Root0ne/Malspark.git")
        return 1

    # Fetch upstream
    print("Fetching upstream...")
    run(["git", "fetch", "upstream"])

    if args.path:
        # Show diff for specific file
        diff = run(["git", "diff", "HEAD", "upstream/main", "--", args.path])
        print(diff[:5000] if diff else "No differences.")
        return 0

    # Check merge base
    mb = run(["git", "merge-base", "HEAD", "upstream/main"]).strip()
    if not mb:
        print("No common ancestor. Histories are unrelated.")
        print("Full diff would be enormous. Use --path for specific files.")
        if args.summary:
            # Show file list differences
            our_files = set(run(["git", "ls-tree", "-r", "--name-only", "HEAD"]).splitlines())
            upstream_files = set(run(["git", "ls-tree", "-r", "--name-only", "upstream/main"]).splitlines())
            print(f"\nOur files: {len(our_files)}")
            print(f"Upstream files: {len(upstream_files)}")
            print(f"Only upstream: {len(upstream_files - our_files)}")
            print(f"Only ours: {len(our_files - upstream_files)}")
            print(f"Common: {len(our_files & upstream_files)}")
        return 0

    # Normal diff
    log = run(["git", "log", "--oneline", f"{mb}..upstream/main"])
    commits = [c for c in log.splitlines() if c.strip()]
    print(f"New upstream commits since fork: {len(commits)}")
    for c in commits[:20]:
        print(f"  {c}")
    if len(commits) > 20:
        print(f"  ... and {len(commits) - 20} more")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
