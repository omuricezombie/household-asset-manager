#!/usr/bin/env python3
"""Anonymous unit tests for scripts/verify_ai_completion_gate.py."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_ai_completion_gate as gate  # noqa: E402


class FakeGitHubClient:
    def __init__(self, fixtures: dict[str, dict]) -> None:
        self.fixtures = fixtures

    def get_json(self, path: str):
        if path not in self.fixtures:
            raise gate.VerificationError(f"404 Not Found in fake client: {path}")
        return copy.deepcopy(self.fixtures[path])


def make_valid_setup():
    repo = "example/synthetic-repo"
    main_sha = "1" * 40
    tag_sha = "1" * 40
    handoff_sha = "2" * 40
    ci_head = "3" * 40

    event = {
        "event_id": "evt-synthetic-001",
        "repo": repo,
        "task_id": "SYNTHETIC-TASK-R1",
        "terminal_result": "DONE_SELF_QA",
        "source_branch": "release-synthetic-r1",
        "source_head": ci_head,
        "handoff_ref": {
            "branch": "qa/synthetic-handoff",
            "sha": handoff_sha,
            "path": "docs/qa/SYNTHETIC-HANDOFF.md",
        },
        "invariants": {
            "branches": {"main": main_sha},
            "tags": {"v0.0.1-test": tag_sha},
        },
        "expected_runs": [
            {
                "run_id": 1001,
                "workflow_name": "Synthetic CI",
                "branch": "main",
                "head_sha": ci_head,
                "expected_conclusion": "success",
            }
        ],
    }

    fixtures = {
        f"/repos/{repo}/contents/docs/qa/SYNTHETIC-HANDOFF.md?ref={handoff_sha}": {
            "type": "file",
            "size": 128,
        },
        f"/repos/{repo}/git/ref/heads/main": {"object": {"type": "commit", "sha": main_sha}},
        f"/repos/{repo}/git/ref/tags/v0.0.1-test": {"object": {"type": "commit", "sha": tag_sha}},
        f"/repos/{repo}/actions/runs/1001": {
            "id": 1001,
            "name": "Synthetic CI",
            "head_branch": "main",
            "head_sha": ci_head,
            "status": "completed",
            "conclusion": "success",
            "html_url": "https://github.com/example/synthetic-repo/actions/runs/1001",
        },
    }
    return event, fixtures


class TestAiCompletionGate(unittest.TestCase):
    def _run_with(self, event, fixtures, extra_files=None, run_attempt=1):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p = d / "event.json"
            p.write_text(json.dumps(event), encoding="utf-8")
            if extra_files:
                for fname, content in extra_files.items():
                    (d / fname).write_text(json.dumps(content), encoding="utf-8")
            return gate.verify_event(
                event_path=p,
                client=FakeGitHubClient(fixtures),
                events_dir=d,
                expected_repo=event.get("repo"),
                run_attempt=run_attempt,
            )

    def test_valid_terminal_results_pass(self):
        for res in ("DONE_SELF_QA", "QA_READY", "DONE", "PARTIAL", "BLOCKED"):
            event, fixtures = make_valid_setup()
            event["terminal_result"] = res
            out = self._run_with(event, fixtures)
            self.assertEqual(out["gate_status"], "PASS")
            self.assertEqual(out["terminal_result"], res)

    def test_non_terminal_rejected(self):
        for bad in ("STARTED", "IN_PROGRESS", "RUNNING", ""):
            event, fixtures = make_valid_setup()
            event["terminal_result"] = bad
            with self.assertRaises(gate.VerificationError):
                self._run_with(event, fixtures)

    def test_missing_handoff_or_bad_sha_rejected(self):
        event, fixtures = make_valid_setup()
        del fixtures[f"/repos/{event['repo']}/contents/docs/qa/SYNTHETIC-HANDOFF.md?ref={event['handoff_ref']['sha']}"]
        with self.assertRaises(gate.VerificationError):
            self._run_with(event, fixtures)

        event2, fixtures2 = make_valid_setup()
        event2["source_head"] = "not-a-sha"
        with self.assertRaises(gate.VerificationError):
            self._run_with(event2, fixtures2)

    def test_main_or_tag_invariant_mismatch_rejected(self):
        event, fixtures = make_valid_setup()
        fixtures[f"/repos/{event['repo']}/git/ref/heads/main"]["object"]["sha"] = "9" * 40
        with self.assertRaises(gate.VerificationError):
            self._run_with(event, fixtures)

        event2, fixtures2 = make_valid_setup()
        fixtures2[f"/repos/{event2['repo']}/git/ref/tags/v0.0.1-test"]["object"]["sha"] = "9" * 40
        with self.assertRaises(gate.VerificationError):
            self._run_with(event2, fixtures2)

    def test_failed_cancelled_incomplete_or_mismatched_run_rejected(self):
        for patch in (
            {"conclusion": "failure"},
            {"conclusion": "cancelled"},
            {"status": "in_progress", "conclusion": None},
            {"head_sha": "8" * 40},
            {"head_branch": "wrong-branch"},
        ):
            event, fixtures = make_valid_setup()
            fixtures[f"/repos/{event['repo']}/actions/runs/1001"].update(patch)
            with self.assertRaises(gate.VerificationError):
                self._run_with(event, fixtures)

    def test_duplicate_event_id_and_rerun_rejected(self):
        event, fixtures = make_valid_setup()
        dup = copy.deepcopy(event)
        with self.assertRaises(gate.VerificationError):
            self._run_with(event, fixtures, extra_files={"dup.json": dup})

        event2, fixtures2 = make_valid_setup()
        with self.assertRaises(gate.VerificationError):
            self._run_with(event2, fixtures2, run_attempt=2)


if __name__ == "__main__":
    unittest.main()
