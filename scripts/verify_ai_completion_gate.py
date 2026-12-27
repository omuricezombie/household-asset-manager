#!/usr/bin/env python3
"""Generic, read-only AI Completion Gate verifier (R2).

Supports push diff mode (--before / --after) so ONLY newly added completion
event JSONs are verified against current invariants and CI runs, while old
events are protected against modification/deletion/renaming and duplicate IDs.
Distinguishes gate evidence PASS from terminal_result completeness.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

COMPLETE_RESULTS = frozenset({"DONE_SELF_QA", "QA_READY", "DONE"})
INCOMPLETE_TERMINAL_RESULTS = frozenset({"PARTIAL", "BLOCKED"})
TERMINAL_RESULTS = COMPLETE_RESULTS | INCOMPLETE_TERMINAL_RESULTS
ZERO_SHA = "0" * 40
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class VerificationError(Exception):
    """Raised when any gate invariant, schema field, diff rule, or CI check fails."""


class GitHubApiClient:
    """Read-only GitHub REST API client (only talks to api.github.com)."""

    def __init__(self, token: str | None = None) -> None:
        self.token = token or os.environ.get("GITHUB_TOKEN") or ""

    def get_json(self, path: str) -> Any:
        if not path.startswith("/"):
            raise VerificationError(f"Invalid API path: {path}")
        url = f"https://api.github.com{path}"
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "ai-completion-gate-r1",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if not self.token and exc.code in (401, 403):
                return self._gh_api_fallback(path)
            raise VerificationError(f"GitHub API HTTP {exc.code} for {path}") from exc
        except urllib.error.URLError as exc:
            raise VerificationError(f"GitHub API network error for {path}: {exc}") from exc

    def _gh_api_fallback(self, path: str) -> Any:
        try:
            out = subprocess.check_output(
                ["gh", "api", path.lstrip("/")],
                stderr=subprocess.STDOUT,
                text=True,
            )
            return json.loads(out)
        except Exception as exc:
            raise VerificationError(f"GitHub API fallback failed for {path}: {exc}") from exc


def _require_non_empty_str(obj: dict[str, Any], key: str) -> str:
    val = obj.get(key)
    if not isinstance(val, str) or not val.strip():
        raise VerificationError(f"Missing or empty field: {key}")
    return val.strip()


def _require_sha(obj: dict[str, Any], key: str) -> str:
    val = _require_non_empty_str(obj, key)
    if not SHA_RE.match(val):
        raise VerificationError(f"Invalid 40-char SHA for {key}: {val}")
    return val


def check_duplicate_event_ids(events_dir: Path) -> None:
    seen: dict[str, Path] = {}
    if not events_dir.is_dir():
        return
    for p in sorted(events_dir.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:
            raise VerificationError(f"Invalid JSON in {p}: {exc}") from exc
        eid = data.get("event_id")
        if isinstance(eid, str) and eid.strip():
            if eid in seen:
                raise VerificationError(
                    f"Duplicate event_id '{eid}' found in {seen[eid].name} and {p.name}"
                )
            seen[eid] = p


def find_added_events_in_push(
    repo_root: Path,
    events_rel_dir: str,
    before_sha: str,
    after_sha: str,
) -> list[Path]:
    """Fail-closed push diff check: allows ONLY newly added *.json events."""
    if not before_sha or not SHA_RE.match(before_sha) or before_sha == ZERO_SHA:
        raise VerificationError(f"Invalid or unknown push before SHA (fail closed): {before_sha!r}")
    if not after_sha or not SHA_RE.match(after_sha) or after_sha == ZERO_SHA:
        raise VerificationError(f"Invalid or unknown push after SHA (fail closed): {after_sha!r}")
    if before_sha == after_sha:
        raise VerificationError("Push before and after SHAs are identical (no new commit)")

    # Reject force pushes / non-fast-forward history rewrites
    anc = subprocess.run(
        ["git", "merge-base", "--is-ancestor", before_sha, after_sha],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if anc.returncode != 0:
        raise VerificationError(
            f"Non-fast-forward or unknown push history ({before_sha} is not an ancestor of {after_sha})"
        )

    diff_out = subprocess.check_output(
        [
            "git",
            "diff",
            "--name-status",
            "--no-renames",
            before_sha,
            after_sha,
            "--",
            events_rel_dir,
        ],
        cwd=repo_root,
        text=True,
    )
    added: list[Path] = []
    for line in diff_out.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t", 1)
        if len(parts) != 2:
            raise VerificationError(f"Unexpected git diff status line: {line}")
        status, rel_path = parts[0].strip(), parts[1].strip()
        if not rel_path.endswith(".json"):
            continue
        if status != "A":
            raise VerificationError(
                f"Old completion event {rel_path} was {status} (only 'A' new events allowed)"
            )
        added.append(repo_root / rel_path)

    if not added:
        raise VerificationError(
            f"No newly added *.json completion event found in {events_rel_dir} between {before_sha} and {after_sha}"
        )
    return sorted(added)


def resolve_tag_peeled_sha(client: GitHubApiClient, repo: str, tag: str) -> str:
    ref = client.get_json(f"/repos/{repo}/git/ref/tags/{urllib.parse.quote(tag, safe='')}")
    obj = ref.get("object") or {}
    obj_type = obj.get("type")
    obj_sha = obj.get("sha", "")
    if obj_type == "commit":
        return obj_sha
    if obj_type == "tag":
        tag_obj = client.get_json(f"/repos/{repo}/git/tags/{obj_sha}")
        peeled = (tag_obj.get("object") or {}).get("sha", "")
        if not SHA_RE.match(peeled):
            raise VerificationError(f"Failed to peel tag {tag}: {tag_obj}")
        return peeled
    raise VerificationError(f"Unexpected tag object type for {tag}: {obj_type}")


def verify_event(
    event_path: Path,
    client: GitHubApiClient,
    events_dir: Path | None = None,
    expected_repo: str | None = None,
    run_attempt: int | None = None,
) -> dict[str, Any]:
    if run_attempt is None:
        run_attempt = int(os.environ.get("GITHUB_RUN_ATTEMPT", "1") or "1")
    print(f"CI run_attempt={run_attempt}", flush=True)
    if run_attempt > 1:
        raise VerificationError(
            f"Re-run detected (run_attempt={run_attempt} > 1): blocking duplicate completion gate success"
        )

    if not event_path.is_file():
        raise VerificationError(f"Event file not found: {event_path}")

    try:
        event = json.loads(event_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise VerificationError(f"Malformed event JSON {event_path}: {exc}") from exc

    if not isinstance(event, dict):
        raise VerificationError("Event JSON root must be an object")

    event_id = _require_non_empty_str(event, "event_id")
    repo = _require_non_empty_str(event, "repo")
    if expected_repo and repo != expected_repo:
        raise VerificationError(f"Repo mismatch: {repo} != {expected_repo}")
    task_id = _require_non_empty_str(event, "task_id")

    terminal_result = _require_non_empty_str(event, "terminal_result")
    if terminal_result not in TERMINAL_RESULTS:
        raise VerificationError(
            f"Non-terminal or invalid terminal_result '{terminal_result}'; allowed={sorted(TERMINAL_RESULTS)}"
        )

    source_branch = _require_non_empty_str(event, "source_branch")
    source_head = _require_sha(event, "source_head")

    if events_dir is not None:
        check_duplicate_event_ids(events_dir)

    # Verify source_head commit exists in repo
    src_commit = client.get_json(f"/repos/{repo}/commits/{source_head}")
    if src_commit.get("sha") != source_head:
        raise VerificationError(f"source_head commit not found or mismatched: {source_head}")

    # Verify HANDOFF reference exists at exact SHA and corresponds to task_id/source_branch/source_head
    handoff = event.get("handoff_ref")
    if not isinstance(handoff, dict):
        raise VerificationError("Missing handoff_ref object")
    _ = _require_non_empty_str(handoff, "branch")
    handoff_sha = _require_sha(handoff, "sha")
    handoff_path = _require_non_empty_str(handoff, "path")
    encoded_path = urllib.parse.quote(handoff_path.lstrip("/"), safe="/")
    content_obj = client.get_json(f"/repos/{repo}/contents/{encoded_path}?ref={handoff_sha}")
    if not isinstance(content_obj, dict) or content_obj.get("type") != "file" or not content_obj.get("size"):
        raise VerificationError(f"HANDOFF file missing or empty: {handoff_path}@{handoff_sha}")

    raw_b64 = content_obj.get("content", "")
    if raw_b64:
        handoff_text = base64.b64decode(raw_b64).decode("utf-8", errors="replace")
        if task_id not in handoff_text:
            raise VerificationError(f"HANDOFF {handoff_path}@{handoff_sha} does not reference task_id '{task_id}'")
        if source_branch not in handoff_text:
            raise VerificationError(f"HANDOFF {handoff_path}@{handoff_sha} does not reference source_branch '{source_branch}'")
        if handoff_sha != source_head and source_head not in handoff_text and source_head[:7] not in handoff_text:
            raise VerificationError(
                f"HANDOFF {handoff_path}@{handoff_sha} does not reference source_head '{source_head}'"
            )

    # Verify immutable branch/tag invariants
    invariants = event.get("invariants") or {}
    if not isinstance(invariants, dict):
        raise VerificationError("invariants must be an object")
    for br, exp_sha in (invariants.get("branches") or {}).items():
        if not SHA_RE.match(str(exp_sha)):
            raise VerificationError(f"Invalid expected SHA for branch {br}: {exp_sha}")
        ref = client.get_json(f"/repos/{repo}/git/ref/heads/{urllib.parse.quote(br, safe='/')}")
        actual = (ref.get("object") or {}).get("sha", "")
        if actual != exp_sha:
            raise VerificationError(f"Branch invariant mismatch for {br}: {actual} != {exp_sha}")
    for tag, exp_sha in (invariants.get("tags") or {}).items():
        if not SHA_RE.match(str(exp_sha)):
            raise VerificationError(f"Invalid expected SHA for tag {tag}: {exp_sha}")
        actual = resolve_tag_peeled_sha(client, repo, tag)
        if actual != exp_sha:
            raise VerificationError(f"Tag invariant mismatch for {tag}: {actual} != {exp_sha}")

    # Verify all expected CI runs
    expected_runs = event.get("expected_runs")
    if not isinstance(expected_runs, list) or not expected_runs:
        raise VerificationError("expected_runs must be a non-empty list")

    verified_runs = []
    for item in expected_runs:
        if not isinstance(item, dict):
            raise VerificationError("Each expected_runs entry must be an object")
        run_id = item.get("run_id")
        if not isinstance(run_id, int) or run_id <= 0:
            raise VerificationError(f"Invalid run_id: {run_id}")
        wf_name = _require_non_empty_str(item, "workflow_name")
        exp_branch = _require_non_empty_str(item, "branch")
        exp_head = _require_sha(item, "head_sha")
        exp_conc = _require_non_empty_str(item, "expected_conclusion")

        run_data = client.get_json(f"/repos/{repo}/actions/runs/{run_id}")
        status = run_data.get("status")
        conclusion = run_data.get("conclusion")
        head_branch = run_data.get("head_branch")
        head_sha = run_data.get("head_sha")
        actual_name = run_data.get("name")

        if status != "completed":
            raise VerificationError(f"Run {run_id} ({wf_name}) not completed: status={status}")
        if conclusion != exp_conc:
            raise VerificationError(
                f"Run {run_id} ({wf_name}) conclusion mismatch: {conclusion} != {exp_conc}"
            )
        if head_branch != exp_branch:
            raise VerificationError(
                f"Run {run_id} ({wf_name}) branch mismatch: {head_branch} != {exp_branch}"
            )
        if head_sha != exp_head:
            raise VerificationError(
                f"Run {run_id} ({wf_name}) head_sha mismatch: {head_sha} != {exp_head}"
            )
        if actual_name != wf_name:
            raise VerificationError(
                f"Run {run_id} workflow_name mismatch: {actual_name} != {wf_name}"
            )

        verified_runs.append(
            {
                "run_id": run_id,
                "workflow_name": actual_name,
                "branch": head_branch,
                "head_sha": head_sha,
                "status": status,
                "conclusion": conclusion,
                "html_url": run_data.get("html_url", ""),
            }
        )

    is_complete = terminal_result in COMPLETE_RESULTS
    completion_status = "COMPLETE" if is_complete else "INCOMPLETE_TERMINAL"

    return {
        "gate_status": "PASS",
        "terminal_result": terminal_result,
        "is_complete": is_complete,
        "completion_status": completion_status,
        "event_id": event_id,
        "repo": repo,
        "task_id": task_id,
        "source_branch": source_branch,
        "source_head": source_head,
        "handoff_ref": {"sha": handoff_sha, "path": handoff_path},
        "verified_runs": verified_runs,
        "run_attempt": run_attempt,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify AI Completion Gate event JSON (R2)")
    parser.add_argument("--event", default=None, help="Single event JSON path (direct mode)")
    parser.add_argument("--before", default=None, help="Push before SHA (diff mode)")
    parser.add_argument("--after", default=None, help="Push after SHA (diff mode)")
    parser.add_argument(
        "--events-dir",
        default="docs/qa/completion-events",
        help="Directory scanned for duplicate event_id and push diffs",
    )
    parser.add_argument("--repo", default=None, help="Expected owner/repo")
    args = parser.parse_args()

    client = GitHubApiClient()
    events_dir = Path(args.events_dir)

    if args.before is not None or args.after is not None:
        if args.event is not None:
            raise VerificationError("Specify either --event or --before/--after, not both")
        repo_root = Path.cwd()
        check_duplicate_event_ids(events_dir)
        added_events = find_added_events_in_push(
            repo_root=repo_root,
            events_rel_dir=args.events_dir,
            before_sha=args.before or "",
            after_sha=args.after or "",
        )
        results = [
            verify_event(
                event_path=p,
                client=client,
                events_dir=events_dir,
                expected_repo=args.repo,
            )
            for p in added_events
        ]
        print(json.dumps({"diff_mode": True, "before": args.before, "after": args.after, "verified_events": results}, indent=2, ensure_ascii=False))
    elif args.event is not None:
        result = verify_event(
            event_path=Path(args.event),
            client=client,
            events_dir=events_dir,
            expected_repo=args.repo,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        raise VerificationError("Must specify --event or --before/--after")


if __name__ == "__main__":
    main()
