#!/usr/bin/env python3
"""Reproducible packager for Cloudflare Pages Preview `qa-publish/`.

Copies ONLY allowlisted runtime files directly from the fixed candidate git
commit (no dirty working-tree reads), adds `qa-fixture.html`, verifies exact
bytes & SHA-256 of every runtime file against git, enforces the 25 MiB per-file
Cloudflare Pages limit, and fails on any missing or unexpected extra file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST_PATH = REPO_ROOT / "scripts" / "qa_publish_allowlist.json"
FIXTURE_TEMPLATE = REPO_ROOT / "scripts" / "qa_fixture_template.html"
MAX_FILE_BYTES = 25 * 1024 * 1024


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_qa_publish(out_dir: Path, candidate_sha: str | None = None) -> dict:
    allowlist = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))
    sha = candidate_sha or allowlist["candidate_head"]
    runtime_files: list[str] = allowlist["runtime_files"]

    if not runtime_files:
        raise RuntimeError("Allowlist runtime_files is empty")
    if not FIXTURE_TEMPLATE.is_file():
        raise FileNotFoundError(f"Missing fixture template: {FIXTURE_TEMPLATE}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    expected_set: set[str] = set()
    total_bytes = 0
    max_seen = 0

    for rel in runtime_files:
        try:
            git_bytes = subprocess.check_output(
                ["git", "show", f"{sha}:{rel}"], cwd=REPO_ROOT
            )
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(f"Missing candidate git object {sha}:{rel}") from exc

        if len(git_bytes) > MAX_FILE_BYTES:
            raise RuntimeError(f"File exceeds 25 MiB limit: {rel} ({len(git_bytes)} bytes)")

        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(git_bytes)

        written = dest.read_bytes()
        if len(written) != len(git_bytes) or sha256_bytes(written) != sha256_bytes(git_bytes):
            raise RuntimeError(f"Integrity mismatch after copy for {rel}")

        expected_set.add(rel)
        total_bytes += len(written)
        max_seen = max(max_seen, len(written))

    # Add anonymous fixture setup page
    fixture_bytes = FIXTURE_TEMPLATE.read_bytes()
    if len(fixture_bytes) > MAX_FILE_BYTES:
        raise RuntimeError(f"Fixture exceeds 25 MiB limit ({len(fixture_bytes)} bytes)")
    fixture_dest = out_dir / "qa-fixture.html"
    fixture_dest.write_bytes(fixture_bytes)
    expected_set.add("qa-fixture.html")
    total_bytes += len(fixture_bytes)
    max_seen = max(max_seen, len(fixture_bytes))

    # Verify exact file set (no missing, no extra files)
    actual_set = {
        p.relative_to(out_dir).as_posix()
        for p in out_dir.rglob("*")
        if p.is_file()
    }
    missing = sorted(expected_set - actual_set)
    extra = sorted(actual_set - expected_set)
    if missing or extra:
        raise RuntimeError(f"File set mismatch: missing={missing}, extra={extra}")

    summary = {
        "candidate_head": sha,
        "out_dir": str(out_dir),
        "runtime_file_count": len(runtime_files),
        "total_packaged_files": len(actual_set),
        "total_bytes": total_bytes,
        "max_file_bytes": max_seen,
        "under_25mib_limit": max_seen <= MAX_FILE_BYTES,
        "fixture_file": "qa-fixture.html",
        "fixture_bytes": len(fixture_bytes),
        "fixture_sha256": sha256_bytes(fixture_bytes),
        "all_runtime_sha256_verified": True,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Build qa-publish/ from fixed candidate commit")
    parser.add_argument("--out", default=str(REPO_ROOT / "qa-publish"), help="Output directory")
    parser.add_argument("--candidate-sha", default=None, help="Override candidate git SHA")
    args = parser.parse_args()

    summary = build_qa_publish(Path(args.out), args.candidate_sha)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
