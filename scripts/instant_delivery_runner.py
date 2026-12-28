#!/usr/bin/env python3
"""Fixed, fail-closed instant delivery runner (package-preview only).

Validates GitHub push metadata, diff scope, request JSON schema, approved
candidate SHA, and builds `qa-publish/` + `qa-publish.zip` into an output
directory outside git tracking (for GitHub Actions artifact upload only).
Never executes arbitrary commands, never pushes to delivery/main branches,
and never reads or writes secrets.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = REPO_ROOT / "scripts" / "instant_delivery_config.json"
DEFAULT_FIXTURE_TEMPLATE = REPO_ROOT / "scripts" / "wallet_qa_fixture_template.html"

ZERO_SHA = "0" * 40
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
REQUEST_PATH_RE = re.compile(r"^docs/qa/delivery-requests/([a-z0-9][a-z0-9-]{2,63})\.json$")
DELIVERY_BRANCH_RE = re.compile(r"^human-qa-[a-z0-9-]+$")
ALLOWED_REQUEST_KEYS = frozenset({
    "request_id",
    "repo",
    "target_branch",
    "operation",
    "source_sha",
    "candidate_version",
    "delivery_branch",
})


class RunnerError(Exception):
    """Fail-closed validation or packaging error."""


def _git(repo_dir: Path, *args: str, text: bool = True) -> str | bytes:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo_dir,
        capture_output=True,
        text=text,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr if isinstance(proc.stderr, str) else proc.stderr.decode("utf-8", errors="replace")
        raise RunnerError(f"git {' '.join(args)} failed: {err.strip()}")
    return proc.stdout


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_config(config_path: Path = DEFAULT_CONFIG_PATH) -> dict:
    if not config_path.is_file():
        raise RunnerError(f"Missing config file: {config_path}")
    return json.loads(config_path.read_text(encoding="utf-8"))


def validate_push_request(
    *,
    repo_dir: Path,
    config: dict,
    repo_name: str,
    branch: str,
    before: str,
    after: str,
    run_attempt: int,
) -> tuple[str, dict]:
    if run_attempt != 1:
        raise RunnerError(f"run_attempt must be 1 (got {run_attempt}); retries are rejected")

    if repo_name != config["repo"]:
        raise RunnerError(f"repo mismatch: expected {config['repo']}, got {repo_name}")
    if branch != config["branch"]:
        raise RunnerError(f"branch mismatch: expected {config['branch']}, got {branch}")

    if not SHA_RE.match(before) or before == ZERO_SHA:
        raise RunnerError(f"invalid or zero before SHA: {before}")
    if not SHA_RE.match(after) or after == ZERO_SHA:
        raise RunnerError(f"invalid or zero after SHA: {after}")

    # Verify fast-forward and single-parent commit
    ff = subprocess.run(
        ["git", "merge-base", "--is-ancestor", before, after],
        cwd=repo_dir,
        capture_output=True,
        check=False,
    )
    if ff.returncode != 0:
        raise RunnerError(f"non-fast-forward push rejected: {before} is not ancestor of {after}")

    parents_line = str(_git(repo_dir, "rev-list", "--parents", "-n", "1", after)).strip()
    parts = parents_line.split()
    if len(parts) != 2:
        raise RunnerError(f"expected single-parent commit at {after}, got {len(parts) - 1} parents")

    # Inspect diff: strictly 1 newly added request JSON in docs/qa/delivery-requests/
    diff_out = str(_git(repo_dir, "diff", "--name-status", "-M", "-C", before, after)).strip()
    if not diff_out:
        raise RunnerError("empty diff between before and after")
    lines = [ln for ln in diff_out.splitlines() if ln.strip()]
    if len(lines) != 1:
        raise RunnerError(f"expected exactly 1 changed file, got {len(lines)}: {lines}")

    status, *paths = lines[0].split("\t")
    if status != "A" or len(paths) != 1:
        raise RunnerError(f"only a single Added (A) file is allowed, got: {lines[0]}")

    rel_path = paths[0]
    m = REQUEST_PATH_RE.match(rel_path)
    if not m:
        raise RunnerError(f"out-of-scope path rejected: {rel_path}")
    filename_id = m.group(1)

    # Load and validate request JSON from `after` git tree (not dirty workspace)
    raw_req = _git(repo_dir, "show", f"{after}:{rel_path}", text=False)
    try:
        req = json.loads(raw_req.decode("utf-8"))
    except Exception as exc:
        raise RunnerError(f"invalid JSON in {rel_path}: {exc}") from exc

    if not isinstance(req, dict):
        raise RunnerError("request JSON must be an object")

    missing = ALLOWED_REQUEST_KEYS - set(req.keys())
    extra = set(req.keys()) - ALLOWED_REQUEST_KEYS
    if missing or extra:
        raise RunnerError(f"schema key mismatch: missing={sorted(missing)}, extra={sorted(extra)}")

    if req["request_id"] != filename_id:
        raise RunnerError(f"request_id '{req['request_id']}' must match filename '{filename_id}'")
    if req["repo"] != config["repo"]:
        raise RunnerError(f"request repo '{req['repo']}' != '{config['repo']}'")
    if req["target_branch"] != config["branch"]:
        raise RunnerError(f"request target_branch '{req['target_branch']}' != '{config['branch']}'")
    if req["operation"] not in config["allowed_operations"]:
        raise RunnerError(f"disallowed operation '{req['operation']}'")
    if not DELIVERY_BRANCH_RE.match(str(req["delivery_branch"])):
        raise RunnerError(f"invalid delivery_branch '{req['delivery_branch']}'")

    source_sha = str(req["source_sha"])
    if not SHA_RE.match(source_sha):
        raise RunnerError(f"invalid source_sha format: {source_sha}")
    approved = config.get("approved_candidates", {})
    if source_sha not in approved:
        raise RunnerError(f"source_sha {source_sha} is not in approved_candidates")

    expected_ver = approved[source_sha]["version"]
    if req["candidate_version"] != expected_ver:
        raise RunnerError(
            f"candidate_version '{req['candidate_version']}' != expected '{expected_ver}'"
        )

    obj_type = str(_git(repo_dir, "cat-file", "-t", source_sha)).strip()
    if obj_type != "commit":
        raise RunnerError(f"source_sha {source_sha} is not a commit ({obj_type})")

    # Duplicate request_id check across all existing request JSONs at `before`
    req_dir = config["request_dir"].rstrip("/")
    tree_list = str(_git(repo_dir, "ls-tree", "-r", "--name-only", before, req_dir)).strip()
    if tree_list:
        for existing_path in tree_list.splitlines():
            if not existing_path.endswith(".json"):
                continue
            old_raw = _git(repo_dir, "show", f"{before}:{existing_path}", text=False)
            try:
                old_obj = json.loads(old_raw.decode("utf-8"))
                if old_obj.get("request_id") == req["request_id"]:
                    raise RunnerError(f"duplicate request_id '{req['request_id']}' found in {existing_path}")
            except RunnerError:
                raise
            except Exception:
                continue

    return rel_path, req


def _parse_sw_runtime_files(sw_text: str) -> tuple[str, list[str], int]:
    cache_m = re.search(r"const CACHE='([^']+)';", sw_text)
    if not cache_m:
        raise RunnerError("CACHE constant not found in service-worker.js")
    cache_name = cache_m.group(1)

    files_m = re.search(r"const FILES=\[(.*?)\];", sw_text, re.S)
    if not files_m:
        raise RunnerError("FILES array not found in service-worker.js")
    entries = re.findall(r"'([^']+)'", files_m.group(1))
    if len(entries) != len(set(entries)):
        raise RunnerError("Duplicate entries in service-worker.js FILES")

    seen: set[str] = set()
    runtime_files: list[str] = []
    for e in entries:
        rel = e.split("?", 1)[0].lstrip("./") or "index.html"
        if rel not in seen:
            seen.add(rel)
            runtime_files.append(rel)
    if "service-worker.js" not in seen:
        seen.add("service-worker.js")
        runtime_files.append("service-worker.js")

    return cache_name, runtime_files, len(entries)


def package_preview(
    *,
    repo_dir: Path,
    config: dict,
    source_sha: str,
    out_dir: Path,
    fixture_template: Path = DEFAULT_FIXTURE_TEMPLATE,
) -> dict:
    approved = config.get("approved_candidates", {}).get(source_sha)
    if not approved:
        raise RunnerError(f"source_sha {source_sha} is not in approved_candidates")

    max_file_bytes = int(config.get("max_file_bytes", 25 * 1024 * 1024))
    retention_days = int(config.get("artifact_retention_days", 14))

    sw_bytes = _git(repo_dir, "show", f"{source_sha}:service-worker.js", text=False)
    sw_text = sw_bytes.decode("utf-8")
    cache_name, runtime_files, sw_url_count = _parse_sw_runtime_files(sw_text)

    if cache_name != approved["sw_cache"]:
        raise RunnerError(f"SW CACHE '{cache_name}' != expected '{approved['sw_cache']}'")
    if sw_url_count != int(approved["sw_files_count"]):
        raise RunnerError(f"SW FILES count {sw_url_count} != expected {approved['sw_files_count']}")

    # Map git blob SHA-1 from ls-tree
    ls_out = str(_git(repo_dir, "ls-tree", "-r", source_sha)).strip()
    blob_map: dict[str, str] = {}
    for line in ls_out.splitlines():
        meta, path = line.split("\t", 1)
        _mode, obj_type, obj_sha = meta.split(" ", 2)
        if obj_type == "blob":
            blob_map[path] = obj_sha

    publish_dir = out_dir / "qa-publish"
    if publish_dir.exists():
        shutil.rmtree(publish_dir)
    publish_dir.mkdir(parents=True, exist_ok=True)

    manifest_files: list[dict] = []
    total_bytes = 0
    max_seen = 0
    expected_set: set[str] = set()

    for rel in runtime_files:
        if rel not in blob_map:
            raise RunnerError(f"Missing git blob in {source_sha}: {rel}")
        data = _git(repo_dir, "show", f"{source_sha}:{rel}", text=False)
        if len(data) > max_file_bytes:
            raise RunnerError(f"File exceeds max_file_bytes ({max_file_bytes}): {rel} ({len(data)})")
        dest = publish_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        written = dest.read_bytes()
        if written != data:
            raise RunnerError(f"Write verification failed for {rel}")
        digest = _sha256_bytes(written)
        manifest_files.append({
            "path": rel,
            "bytes": len(written),
            "sha256": digest,
            "git_blob_sha1": blob_map[rel],
        })
        expected_set.add(rel)
        total_bytes += len(written)
        max_seen = max(max_seen, len(written))

    # Validate manifest.webmanifest
    manifest_path = publish_dir / "manifest.webmanifest"
    if not manifest_path.is_file():
        raise RunnerError("manifest.webmanifest missing from packaged files")
    web_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for icon in web_manifest.get("icons", []):
        icon_rel = str(icon.get("src", "")).lstrip("./")
        if not (publish_dir / icon_rel).is_file():
            raise RunnerError(f"Manifest icon missing from packaged files: {icon_rel}")

    # Render anonymous QA fixture
    if not fixture_template.is_file():
        raise RunnerError(f"Missing fixture template: {fixture_template}")
    fixture_html = (
        fixture_template.read_text(encoding="utf-8")
        .replace("{{CANDIDATE_SHA}}", source_sha)
        .replace("{{CANDIDATE_VERSION}}", approved["version"])
    )
    fixture_bytes = fixture_html.encode("utf-8")
    if len(fixture_bytes) > max_file_bytes:
        raise RunnerError(f"qa-fixture.html exceeds max_file_bytes: {len(fixture_bytes)}")
    (publish_dir / "qa-fixture.html").write_bytes(fixture_bytes)
    expected_set.add("qa-fixture.html")
    total_bytes += len(fixture_bytes)
    max_seen = max(max_seen, len(fixture_bytes))

    actual_set = {p.relative_to(publish_dir).as_posix() for p in publish_dir.rglob("*") if p.is_file()}
    if actual_set != expected_set:
        raise RunnerError(
            f"Packaged file set mismatch: missing={sorted(expected_set - actual_set)}, extra={sorted(actual_set - expected_set)}"
        )

    manifest_out = {
        "source_sha": source_sha,
        "candidate_version": approved["version"],
        "sw_cache": cache_name,
        "sw_files_count": sw_url_count,
        "runtime_file_count": len(runtime_files),
        "total_packaged_files": len(actual_set),
        "total_bytes": total_bytes,
        "max_file_bytes": max_seen,
        "under_25mib_limit": max_seen <= max_file_bytes,
        "fixture_file": "qa-fixture.html",
        "fixture_bytes": len(fixture_bytes),
        "fixture_sha256": _sha256_bytes(fixture_bytes),
        "files": manifest_files,
    }
    (out_dir / "qa-publish-manifest.json").write_text(
        json.dumps(manifest_out, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Create ZIP and verify CRC-32 of every entry
    zip_path = out_dir / "qa-publish.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in sorted(actual_set):
            zf.write(publish_dir / rel, arcname=f"qa-publish/{rel}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_entry = zf.testzip()
        if bad_entry is not None:
            raise RunnerError(f"ZIP CRC verification failed at entry: {bad_entry}")
        zip_entries = len(zf.namelist())

    zip_bytes = zip_path.read_bytes()
    summary = {
        "source_sha": source_sha,
        "candidate_version": approved["version"],
        "runtime_file_count": len(runtime_files),
        "total_packaged_files": len(actual_set),
        "total_bytes": total_bytes,
        "max_file_bytes": max_seen,
        "under_25mib_limit": max_seen <= max_file_bytes,
        "zip_path": str(zip_path),
        "zip_bytes": len(zip_bytes),
        "zip_sha256": _sha256_bytes(zip_bytes),
        "zip_entries": zip_entries,
        "crc_verified": True,
        "artifact_retention_days": retention_days,
    }
    (out_dir / "package_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Fixed instant delivery runner")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Validate push event and execute package-preview")
    p_run.add_argument("--repo", required=True)
    p_run.add_argument("--branch", required=True)
    p_run.add_argument("--before", required=True)
    p_run.add_argument("--after", required=True)
    p_run.add_argument("--run-attempt", type=int, required=True)
    p_run.add_argument("--out-dir", required=True)
    p_run.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))

    p_pkg = sub.add_parser("package-dry-run", help="Dry-run package-preview for an approved SHA")
    p_pkg.add_argument("--source-sha", required=True)
    p_pkg.add_argument("--out-dir", required=True)
    p_pkg.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))

    args = parser.parse_args()
    config = load_config(Path(args.config))

    try:
        if args.cmd == "run":
            rel_path, req = validate_push_request(
                repo_dir=REPO_ROOT,
                config=config,
                repo_name=args.repo,
                branch=args.branch,
                before=args.before,
                after=args.after,
                run_attempt=args.run_attempt,
            )
            summary = package_preview(
                repo_dir=REPO_ROOT,
                config=config,
                source_sha=req["source_sha"],
                out_dir=Path(args.out_dir),
            )
            print(json.dumps({"request_path": rel_path, "request": req, "summary": summary}, ensure_ascii=False, indent=2))
        elif args.cmd == "package-dry-run":
            summary = package_preview(
                repo_dir=REPO_ROOT,
                config=config,
                source_sha=args.source_sha,
                out_dir=Path(args.out_dir),
            )
            print(json.dumps(summary, ensure_ascii=False, indent=2))
    except RunnerError as exc:
        print(f"RUNNER_ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
