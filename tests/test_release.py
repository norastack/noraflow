"""Read-only GitHub adapter tests, without credentials, network or deployment."""

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".github/ci"))
import policy
import project


class Release(unittest.TestCase):
    def test_trusted_download_and_attempt_history(self):
        commit = "a" * 40
        run = dict(
            head_sha=commit,
            id=31,
            run_attempt=2,
            head_branch="main",
            event="push",
            status="completed",
            conclusion="success",
        )
        previous = dict(run, run_attempt=1, conclusion="cancelled")

        def api(path):
            if path == "actions/runs/31/attempts/1":
                return previous
            self.assertIn(
                "actions/workflows/ci.yml/runs?event=push&branch=main&head_sha=" + commit, path
            )
            return dict(total_count=1, workflow_runs=[run])

        report = dict(
            sha=commit,
            policy=commit,
            stage="main",
            status="pass",
            run=31,
            attempt=2,
            checks={k: dict(status="pass", exit=0) for k in project.MAIN_CHECKS},
            required=sorted(project.MAIN_CHECKS),
            artifact=project.ARTIFACT,
            sha256=hashlib.sha256(b"tested").hexdigest(),
        )

        def download(argv, check, timeout):
            self.assertTrue(check)
            self.assertEqual(argv[:4], ["gh", "run", "download", "31"])
            self.assertIn("evidence-31-2", argv)
            (Path(argv[-1]) / "report.json").write_text(json.dumps(report))

        with (
            tempfile.TemporaryDirectory() as folder,
            patch("policy.api", api),
            patch("policy.subprocess.run", download),
            patch.dict(os.environ, GITHUB_REPOSITORY="demo/fixture"),
        ):
            file = Path(folder) / project.ARTIFACT
            file.write_bytes(b"tested")
            policy.release(commit, file)
            file.write_bytes(b"modified")
            (file.parent / "report.json").write_text(
                json.dumps(dict(report, sha256=policy.digest(file)))
            )
            with self.assertRaises(ValueError):
                policy.release(commit, file)
            previous["conclusion"] = "failure"
            file.write_bytes(b"tested")
            with self.assertRaises(ValueError):
                policy.release(commit, file)

    def test_incomplete_api_response(self):
        with (
            patch("policy.api", return_value=dict(total_count=2, workflow_runs=[])),
            self.assertRaises(ValueError),
        ):
            policy.lookup("a" * 40)

    def test_success_with_self_selected_only_check_is_not_release_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / project.ARTIFACT
            file.write_bytes(b"payload")
            state = dict(sha="A", result="success", run=1, attempt=1)
            record = dict(
                stage="main",
                sha="A",
                status="pass",
                policy="A",
                run=1,
                attempt=1,
                artifact=file.name,
                sha256=policy.digest(file),
                required=["package"],
                checks={"package": {"status": "pass", "exit": 0}},
            )
            self.assertFalse(policy.eligible(state, record, file))

    def test_merge_requires_green_main_evidence_and_current_target(self):
        current = dict(
            state="open",
            base=dict(ref="main", sha="B"),
            head=dict(sha="H"),
            merge_commit_sha="M",
            user=dict(login="author"),
        )
        evidence = dict(
            base="B", head="H", sha="M", checks={"tests": {"status": "pass"}}, required=["tests"]
        )
        state = dict(sha="B", result="success", run=31, attempt=2)
        with (
            patch("policy.api", return_value=current),
            patch("policy.lookup", return_value=state),
            patch("policy.subprocess.run", side_effect=FileNotFoundError("missing record")),
            patch.dict(os.environ, GITHUB_REPOSITORY="demo/fixture"),
        ):
            with self.assertRaises((FileNotFoundError, ValueError)):
                policy.merge(1, evidence)
