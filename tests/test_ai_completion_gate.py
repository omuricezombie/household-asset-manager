#!/usr/bin/env python3
"""Anonymous unit tests for scripts/verify_ai_completion_gate.py (R2)."""

from __future__ import annotations

import base64
import copy
import json
import subprocess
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


def b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def make_valid_setup(
    event_id: str = "evt-synthetic-001",
    task_id: str = "SYNTHETIC-TASK-R2",
    main_sha: str = "1" * 40,
    ci_head: str = "3" * 40,
    handoff_sha: str = "2" * 40,
    terminal_result: str = "DONE_SELF_QA",
):
    repo = "example/synthetic-repo"
    tag_sha = main_sha
    handoff_body = f"# {task_id}\n- branch: release-synthetic-r2\n- head: {ci_head}\n"

    event = {
        "event_id": event_id,
        "repo": repo,
        "task_id": task_id,
        "terminal_result": terminal_result,
        "source_branch": "release-synthetic-r2",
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
        f"/repos/{repo}/commits/{ci_head}": {"sha": ci_head},
        f"/repos/{repo}/contents/docs/qa/SYNTHETIC-HANDOFF.md?ref={handoff_sha}": {
            "type": "file",
            "size": len(handoff_body),
            "content": b64(handoff_body),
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


def init_temp_git_repo(root: Path) -> None:
    subprocess.check_call(["git", "init", "-q"], cwd=root)
    subprocess.check_call(["git", "config", "user.email", "qa@example.invalid"], cwd=root)
    subprocess.check_call(["git", "config", "user.name", "QA Bot"], cwd=root)


def git_commit_all(root: Path, msg: str) -> str:
    subprocess.check_call(["git", "add", "-A"], cwd=root)
    subprocess.check_call(["git", "commit", "-q", "-m", msg], cwd=root)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()


class TestAiCompletionGateR2(unittest.TestCase):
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

    def test_terminal_result_distinction(self):
        for res in ("DONE_SELF_QA", "QA_READY", "DONE"):
            event, fixtures = make_valid_setup(terminal_result=res)
            out = self._run_with(event, fixtures)
            self.assertEqual(out["gate_status"], "PASS")
            self.assertTrue(out["is_complete"])
            self.assertEqual(out["completion_status"], "COMPLETE")

        for res in ("PARTIAL", "BLOCKED"):
            event, fixtures = make_valid_setup(terminal_result=res)
            out = self._run_with(event, fixtures)
            self.assertEqual(out["gate_status"], "PASS")
            self.assertEqual(out["terminal_result"], res)
            self.assertFalse(out["is_complete"])
            self.assertEqual(out["completion_status"], "INCOMPLETE_TERMINAL")

    def test_non_terminal_rejected(self):
        for bad in ("STARTED", "IN_PROGRESS", "RUNNING", ""):
            event, fixtures = make_valid_setup(terminal_result=bad)
            with self.assertRaises(gate.VerificationError):
                self._run_with(event, fixtures)

    def test_source_head_and_handoff_correspondence(self):
        # Missing source_head commit
        event, fixtures = make_valid_setup()
        del fixtures[f"/repos/{event['repo']}/commits/{event['source_head']}"]
        with self.assertRaises(gate.VerificationError):
            self._run_with(event, fixtures)

        # HANDOFF does not reference source_head
        event2, fixtures2 = make_valid_setup()
        key = f"/repos/{event2['repo']}/contents/docs/qa/SYNTHETIC-HANDOFF.md?ref={event2['handoff_ref']['sha']}"
        fixtures2[key]["content"] = b64("# SYNTHETIC-TASK-R2\n- branch: release-synthetic-r2\n- head: deadbeef\n")
        with self.assertRaises(gate.VerificationError):
            self._run_with(event2, fixtures2)

    def test_old_event_ignored_when_main_advances(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            init_temp_git_repo(root)
            ev_dir = root / "docs" / "qa" / "completion-events"
            ev_dir.mkdir(parents=True)

            # Old event pinned to old main ("1"*40)
            old_ev, _ = make_valid_setup(event_id="evt-old-001", main_sha="1" * 40)
            (ev_dir / "old.json").write_text(json.dumps(old_ev), encoding="utf-8")
            before_sha = git_commit_all(root, "add old event")

            # New event pinned to new main ("4"*40)
            new_ev, new_fixtures = make_valid_setup(event_id="evt-new-002", main_sha="4" * 40)
            (ev_dir / "new.json").write_text(json.dumps(new_ev), encoding="utf-8")
            after_sha = git_commit_all(root, "add new event")

            added = gate.find_added_events_in_push(
                root, "docs/qa/completion-events", before_sha, after_sha
            )
            self.assertEqual([p.name for p in added], ["new.json"])

            gate.check_duplicate_event_ids(ev_dir)
            out = gate.verify_event(
                added[0],
                FakeGitHubClient(new_fixtures),
                events_dir=ev_dir,
                expected_repo=new_ev["repo"],
                run_attempt=1,
            )
            self.assertEqual(out["gate_status"], "PASS")
            self.assertEqual(out["event_id"], "evt-new-002")

    def test_fail_closed_on_modify_delete_rename_or_bad_before(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            init_temp_git_repo(root)
            ev_dir = root / "docs" / "qa" / "completion-events"
            ev_dir.mkdir(parents=True)

            old_ev, _ = make_valid_setup(event_id="evt-old-001")
            (ev_dir / "old.json").write_text(json.dumps(old_ev), encoding="utf-8")
            before_sha = git_commit_all(root, "add old event")

            # Modify old event -> fail closed
            old_ev["terminal_result"] = "DONE"
            (ev_dir / "old.json").write_text(json.dumps(old_ev), encoding="utf-8")
            mod_sha = git_commit_all(root, "modify old event")
            with self.assertRaises(gate.VerificationError):
                gate.find_added_events_in_push(root, "docs/qa/completion-events", before_sha, mod_sha)

            # Delete old event -> fail closed
            (ev_dir / "old.json").unlink()
            (ev_dir / "new.json").write_text(json.dumps(old_ev), encoding="utf-8")
            del_sha = git_commit_all(root, "delete old and add new")
            with self.assertRaises(gate.VerificationError):
                gate.find_added_events_in_push(root, "docs/qa/completion-events", before_sha, del_sha)

            # Unknown / zero / non-ancestor before SHA -> fail closed
            for bad_before in ("", gate.ZERO_SHA, "9" * 40, del_sha):
                with self.assertRaises(gate.VerificationError):
                    gate.find_added_events_in_push(root, "docs/qa/completion-events", bad_before, before_sha)

    def test_duplicate_event_id_rerun_and_ci_mismatch_rejected(self):
        event, fixtures = make_valid_setup()
        dup = copy.deepcopy(event)
        with self.assertRaises(gate.VerificationError):
            self._run_with(event, fixtures, extra_files={"dup.json": dup})

        event2, fixtures2 = make_valid_setup()
        with self.assertRaises(gate.VerificationError):
            self._run_with(event2, fixtures2, run_attempt=2)

        event3, fixtures3 = make_valid_setup()
        fixtures3[f"/repos/{event3['repo']}/actions/runs/1001"]["conclusion"] = "failure"
        with self.assertRaises(gate.VerificationError):
            self._run_with(event3, fixtures3)


if __name__ == "__main__":
    unittest.main()
