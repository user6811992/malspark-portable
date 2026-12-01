"""Build and (optionally) publish a portable release bundle.

Usage:
    python scripts/release_portable.py                 # build bundle only
    python scripts/release_portable.py --tag v0.3.0    # build + create GitHub release
    python scripts/release_portable.py --tag v0.3.0 --draft  # draft release

Builds the one-file exe (if missing), creates the portable zip bundle via
make_portable_bundle.py, and optionally uploads to a GitHub release.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str], cwd: Path | None = None) -> int:
    print(f"$ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd or ROOT)
    return result.returncode


def build_bundle() -> Path:
    """Build the portable zip bundle. Returns path to the zip."""
    # Ensure exe exists
    exe = ROOT / "dist" / "malspark-portable.exe"
    if not exe.is_file():
        print("Building one-file exe...")
        rc = run([sys.executable, "scripts/build_portable.py", "--onefile", "--clean"], cwd=ROOT)
        if rc != 0:
            raise RuntimeError("Build failed")
    # Create bundle
    rc = run([sys.executable, "scripts/make_portable_bundle.py"], cwd=ROOT)
    if rc != 0:
        raise RuntimeError("Bundle creation failed")
    # Find the zip
    bundles = sorted((ROOT / "dist").glob("malspark-portable-*.zip"), key=lambda p: p.stat().st_mtime)
    if not bundles:
        raise RuntimeError("No bundle zip found in dist/")
    return bundles[-1]


def create_release(tag: str, zip_path: Path, draft: bool = False) -> int:
    """Create a GitHub release and upload the bundle."""
    title = tag
    cmd = ["gh", "release", "create", tag, str(zip_path), "--title", title, "--generate-notes"]
    if draft:
        cmd.append("--draft")
    return run(cmd, cwd=ROOT)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and publish portable release")
    parser.add_argument("--tag", help="Git tag for the release (e.g., v0.3.0)")
    parser.add_argument("--draft", action="store_true", help="Create as draft release")
    parser.add_argument("--skip-build", action="store_true", help="Skip build, use existing bundle")
    args = parser.parse_args()

    if args.skip_build:
        bundles = sorted((ROOT / "dist").glob("malspark-portable-*.zip"), key=lambda p: p.stat().st_mtime)
        if not bundles:
            print("No existing bundle found. Run without --skip-build.", file=sys.stderr)
            return 2
        zip_path = bundles[-1]
    else:
        zip_path = build_bundle()

    print(f"\nBundle: {zip_path} ({zip_path.stat().st_size // (1024*1024)} MB)")

    if args.tag:
        rc = create_release(args.tag, zip_path, draft=args.draft)
        if rc != 0:
            print("Release creation failed.", file=sys.stderr)
            return rc
        print(f"\nRelease {args.tag} created with {zip_path.name}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
