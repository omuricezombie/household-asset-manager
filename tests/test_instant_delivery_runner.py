#!/usr/bin/env python3
"""Unit & failure-case tests for scripts/instant_delivery_runner.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import instant_delivery_runner as runner  # noqa: E402

APPROVED_SHA = "4f34b373eaa82bf9db1e2d6ded42358f9350b687"


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _commit_file(repo: Path, rel: str, content: str, msg: str = "commit") -> str:
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    _git(repo, "add", rel)
    _git(repo, "commit", "-m", msg)
    return _git(repo, "rev-parse", "HEAD")


class InstantDeliveryRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = runner.load_config(REPO_ROOT / "scripts" / "instant_delivery_config.json")
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        _git(self.repo, "init")
        _git(self.repo, "config", "user.name", "QA Bot")
        _git(self.repo, "config", "user.email", "qa@example.invalid")
        # Seed dummy commit + approved SHA object? For validation unit tests, we can test
        # validate_push_request against a real local git repo or the real repo!
        # Here we use a fake config pointing to a commit in self.repo for schema/diff tests,
        # and test package_preview directly against REPO_ROOT @ APPROVED_SHA!
        self.base_sha = _commit_file(self.repo, "README.md", "base\n", "base")
        self.approved_local = _commit_file(self.repo, "app.txt", "ok\n", "approved")
        self.local_config = {
            **self.config,
            "approved_candidates": {
                self.approved_local: {
                    "version": "v0.2.94-candidate.1",
                    "candidate_branch": "candidate-wallet-history-rebase-r1",
                }
            },
        }

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _valid_req(self, req_id: str = "req-wallet-0294c1-r1", **overrides) -> dict:
        data = {
            "request_id": req_id,
            "repo": self.local_config["repo"],
            "target_branch": self.local_config["branch"],
            "operation": "package-preview",
            "source_sha": self.approved_local,
            "candidate_version": "v0.2.94-candidate.1",
            "delivery_branch": "human-qa-wallet-0294c1",
        }
        data.update(overrides)
        return data

    def test_valid_single_request_passes_validation(self) -> None:
        after = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-wallet-0294c1-r1.json",
            json.dumps(self._valid_req()),
            "add valid request",
        )
        rel_path, req = runner.validate_push_request(
            repo_dir=self.repo,
            config=self.local_config,
            repo_name=self.local_config["repo"],
            branch=self.local_config["branch"],
            before=self.approved_local,
            after=after,
            run_attempt=1,
        )
        self.assertEqual(rel_path, "docs/qa/delivery-requests/req-wallet-0294c1-r1.json")
        self.assertEqual(req["operation"], "package-preview")

    def test_reject_unapproved_source_sha(self) -> None:
        other_sha = _commit_file(self.repo, "other.txt", "other\n", "other")
        after = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-bad-sha.json",
            json.dumps(self._valid_req("req-bad-sha", source_sha=other_sha)),
        )
        with self.assertRaisesRegex(runner.RunnerError, "not in approved_candidates"):
            runner.validate_push_request(
                repo_dir=self.repo,
                config=self.local_config,
                repo_name=self.local_config["repo"],
                branch=self.local_config["branch"],
                before=other_sha,
                after=after,
                run_attempt=1,
            )

    def test_reject_duplicate_request_id(self) -> None:
        c1 = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-dup-1.json",
            json.dumps(self._valid_req("req-dup-1")),
        )
        c2 = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-dup-2.json",
            json.dumps(self._valid_req("req-dup-2") | {"request_id": "req-dup-2"}),
        )
        # Put same request_id as req-dup-1 in a different filename? Both filename mismatch & dup check
        # Let's test exact duplicate by putting request_id='req-dup-1' inside req-dup-1.json vs another file with same request_id
        c3 = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-dup-1-copy.json",
            json.dumps(self._valid_req("req-dup-1")),
        )
        with self.assertRaisesRegex(runner.RunnerError, "must match filename"):
            runner.validate_push_request(
                repo_dir=self.repo,
                config=self.local_config,
                repo_name=self.local_config["repo"],
                branch=self.local_config["branch"],
                before=c2,
                after=c3,
                run_attempt=1,
            )
        # Also test direct duplicate where prior file has same request_id
        p_prior = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/legacy-alias.json",
            json.dumps(self._valid_req("req-dup-target")),
        )
        p_new = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-dup-target.json",
            json.dumps(self._valid_req("req-dup-target")),
        )
        with self.assertRaisesRegex(runner.RunnerError, "duplicate request_id"):
            runner.validate_push_request(
                repo_dir=self.repo,
                config=self.local_config,
                repo_name=self.local_config["repo"],
                branch=self.local_config["branch"],
                before=p_prior,
                after=p_new,
                run_attempt=1,
            )

    def test_reject_out_of_scope_path(self) -> None:
        after = _commit_file(self.repo, "scripts/evil.py", "print(1)\n")
        with self.assertRaisesRegex(runner.RunnerError, "out-of-scope path"):
            runner.validate_push_request(
                repo_dir=self.repo,
                config=self.local_config,
                repo_name=self.local_config["repo"],
                branch=self.local_config["branch"],
                before=self.approved_local,
                after=after,
                run_attempt=1,
            )

    def test_reject_multiple_diffs_in_push(self) -> None:
        c1 = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-multi-1.json",
            json.dumps(self._valid_req("req-multi-1")),
        )
        c2 = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-multi-2.json",
            json.dumps(self._valid_req("req-multi-2")),
        )
        with self.assertRaisesRegex(runner.RunnerError, "expected exactly 1 changed file"):
            runner.validate_push_request(
                repo_dir=self.repo,
                config=self.local_config,
                repo_name=self.local_config["repo"],
                branch=self.local_config["branch"],
                before=self.approved_local,
                after=c2,
                run_attempt=1,
            )

    def test_reject_modified_existing_request(self) -> None:
        c1 = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-mod-1.json",
            json.dumps(self._valid_req("req-mod-1")),
        )
        c2 = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-mod-1.json",
            json.dumps(self._valid_req("req-mod-1", delivery_branch="human-qa-other")),
        )
        with self.assertRaisesRegex(runner.RunnerError, "only a single Added"):
            runner.validate_push_request(
                repo_dir=self.repo,
                config=self.local_config,
                repo_name=self.local_config["repo"],
                branch=self.local_config["branch"],
                before=c1,
                after=c2,
                run_attempt=1,
            )

    def test_reject_retry_attempt_and_non_ff_and_disallowed_op(self) -> None:
        after = _commit_file(
            self.repo,
            "docs/qa/delivery-requests/req-op.json",
            json.dumps(self._valid_req("req-op", operation="deploy-prod")),
        )
        with self.assertRaisesRegex(runner.RunnerError, "run_attempt must be 1"):
            runner.validate_push_request(
                repo_dir=self.repo,
                config=self.local_config,
                repo_name=self.local_config["repo"],
                branch=self.local_config["branch"],
                before=self.approved_local,
                after=after,
                run_attempt=2,
            )
        with self.assertRaisesRegex(runner.RunnerError, "disallowed operation"):
            runner.validate_push_request(
                repo_dir=self.repo,
                config=self.local_config,
                repo_name=self.local_config["repo"],
                branch=self.local_config["branch"],
                before=self.approved_local,
                after=after,
                run_attempt=1,
            )
        with self.assertRaisesRegex(runner.RunnerError, "invalid or zero before SHA"):
            runner.validate_push_request(
                repo_dir=self.repo,
                config=self.local_config,
                repo_name=self.local_config["repo"],
                branch=self.local_config["branch"],
                before=runner.ZERO_SHA,
                after=after,
                run_attempt=1,
            )

    def test_package_preview_real_approved_candidate(self) -> None:
        # Verify package_preview builds qa-publish/ and qa-publish.zip from fixed commit 4f34b373
        check = subprocess.run(
            ["git", "cat-file", "-e", f"{APPROVED_SHA}^{{commit}}"],
            cwd=REPO_ROOT,
            capture_output=True,
        )
        if check.returncode != 0:
            self.skipTest(f"Candidate commit {APPROVED_SHA} not fetched locally")

        with tempfile.TemporaryDirectory() as out_tmp:
            out_dir = Path(out_tmp)
            summary = runner.package_preview(
                repo_dir=REPO_ROOT,
                config=self.config,
                source_sha=APPROVED_SHA,
                out_dir=out_dir,
            )
            self.assertEqual(summary["source_sha"], APPROVED_SHA)
            self.assertEqual(summary["candidate_version"], "v0.2.94-candidate.1")
            self.assertTrue(summary["under_25mib_limit"])
            self.assertTrue(summary["crc_verified"])
            self.assertEqual(summary["runtime_file_count"], 344)
            self.assertEqual(summary["total_packaged_files"], 345)
            self.assertTrue((out_dir / "qa-publish" / "qa-fixture.html").is_file())
            self.assertTrue((out_dir / "qa-publish-manifest.json").is_file())
            self.assertTrue((out_dir / "qa-publish.zip").is_file())


if __name__ == "__main__":
    unittest.main()
