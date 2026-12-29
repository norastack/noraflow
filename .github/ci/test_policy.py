import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import project
from pipeline import Checks, scope
from policy import complete, digest, eligible, main_state, merge, merge_allowed


class Policy(unittest.TestCase):
    def test_merge_recovery(self):
        a, b, c = [
            dict(sha=s, result=r, run=i)
            for i, (s, r) in enumerate([("A", "success"), ("B", "failure"), ("C", "pending")], 1)
        ]
        pr = dict(base="B", head="H", tested="M", result="success")
        self.assertFalse(merge_allowed(pr, b, []))
        review = dict(action="Fix", failure=2, head="H", authorized=True)
        self.assertTrue(merge_allowed(pr, b, [review]))
        self.assertTrue(merge_allowed(pr, b, [dict(review, action="Revert")]))
        for change in [
            dict(authorized=False),
            dict(head="old"),
            dict(failure=1),
            dict(action="Feature"),
        ]:
            self.assertFalse(merge_allowed(pr, b, [dict(review, **change)]))
        for result in ["cancelled", "timed_out", "failure", "skipped", "pending"]:
            self.assertFalse(merge_allowed(dict(pr, result=result), b, [review]))
        self.assertFalse(merge_allowed(pr, a, []))
        self.assertFalse(merge_allowed(dict(pr, base="C"), c, []))
        self.assertTrue(merge_allowed(dict(pr, base="C"), dict(c, result="success"), []))
        self.assertFalse(merge_allowed(dict(pr, base="C"), dict(c, result="failure"), []))

    def test_evidence_is_fail_closed(self):
        self.assertFalse(complete([], {}))
        self.assertFalse(complete(["a", "b"], {"a": {"status": "pass"}}))
        for status in ["fail", "skip", "cancelled", "timeout", "not-run", "n/a"]:
            self.assertFalse(complete(["a"], {"a": {"status": status}}))

    def test_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / project.ARTIFACT
            file.write_bytes(b"tested")
            record = dict(
                sha="A",
                stage="main",
                policy="A",
                status="pass",
                run=1,
                attempt=1,
                required=sorted(project.MAIN_CHECKS),
                checks={k: dict(status="pass", exit=0) for k in project.MAIN_CHECKS},
                artifact=file.name,
                sha256=digest(file),
            )
            state = dict(sha="A", result="success", run=1, attempt=1)
            self.assertTrue(eligible(state, record, file))
            for change in [
                dict(sha="B"),
                dict(attempt=2),
                dict(run=2),
                dict(result="failure"),
                dict(result="pending"),
                dict(result="cancelled"),
            ]:
                self.assertFalse(eligible(dict(state, **change), record, file))
            for change in [dict(stage="pr"), dict(artifact="other"), dict(checks={}), dict(sha="B")]:
                self.assertFalse(eligible(state, dict(record, **change), file))
            self.assertFalse(eligible(state, dict(record, required=record["required"][1:]), file))
            self.assertFalse(eligible(state, dict(record, simulation=True), file))
            file.write_bytes(b"replaced")
            self.assertFalse(eligible(state, record, file))

    def test_nonempty_lint_output_fails_even_with_zero_exit(self):
        job = Checks(dict(checks={}))
        with self.assertRaises(ValueError):
            job.run("format", [sys.executable, "-c", "print('bad.go')"], expect_empty=True)
        self.assertEqual(job.report["checks"]["format"]["status"], "fail")
        self.assertIn("bad.go", job.report["checks"]["format"]["reason"])

    def test_late_run(self):
        def run(sha, result, i):
            return dict(
                id=i,
                head_sha=sha,
                head_branch="main",
                event="push",
                status="completed",
                conclusion=result,
                run_attempt=1,
            )

        a, b = run("A", "success", 1), run("B", "failure", 2)
        self.assertEqual(main_state("B", [b, a])["result"], "failure")
        self.assertEqual(main_state("A", [b, a])["result"], "success")
        self.assertEqual(main_state("C", [b, a])["result"], "missing")
        self.assertNotEqual(main_state("B", [b, run("B", "success", 3)])["result"], "success")
        self.assertNotEqual(main_state("B", [dict(b, event="pull_request")])["result"], "success")

    def test_target_can_change_while_loading_main_report(self):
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
        report = dict(
            sha="B",
            stage="main",
            policy="B",
            status="pass",
            artifact=project.ARTIFACT,
            sha256="c" * 64,
            run=31,
            attempt=2,
            required=sorted(project.MAIN_CHECKS),
            checks={k: dict(status="pass", exit=0) for k in project.MAIN_CHECKS},
        )
        with (
            patch(
                "policy.api",
                side_effect=[current, current, current, dict(current, head=dict(sha="new"))],
            ) as api,
            patch("policy.lookup", return_value=state),
            patch("policy.read_record", return_value=report) as receipt,
        ):
            self.assertEqual(merge(1, evidence, remaining=lambda: 0.25), state)
            self.assertEqual(receipt.call_args.kwargs["timeout"], 0.25)
            self.assertEqual(api.call_args.kwargs["timeout"], 0.25)
            with self.assertRaises(ValueError):
                merge(1, evidence)
        with (
            patch("policy.api", return_value=current),
            patch("policy.lookup", return_value=state),
            patch("policy.read_record", return_value=dict(report, checks={})),
        ):
            with self.assertRaises(ValueError):
                merge(1, evidence)

    def test_shared_deadline(self):
        job = Checks(dict(checks={}), time.monotonic() + 0.45)
        job.run("first", [sys.executable, "-c", "import time; time.sleep(.25)"])
        with self.assertRaises(TimeoutError):
            job.run("second", [sys.executable, "-c", "import time; time.sleep(.35)"])
        self.assertEqual(job.report["checks"]["second"]["status"], "timeout")

    def test_pr_history(self):
        with tempfile.TemporaryDirectory() as tmp:

            def git(*args):
                return subprocess.check_output(["git", "-C", tmp, *args]).decode().strip()

            def commit():
                git("add", ".")
                git("-c", "user.name=T", "-c", "user.email=t@example.org", "commit", "-qm", "fixture")
                return git("rev-parse", "HEAD")

            git("init", "-q")
            p = Path(tmp) / "file one"
            p.write_text("a")
            base = commit()
            p.rename(Path(tmp) / "file two")
            commit()
            (Path(tmp) / "last").write_text("b")
            head = commit()
            self.assertEqual(
                scope(Path(tmp), base, head, head)["paths"], ["file one", "file two", "last"]
            )
            for ref in [head, "0" * 40]:
                with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                    scope(Path(tmp), ref, head, head)

    def test_job_contract(self):
        import yaml

        # The protected copy of this test may run against a PR checkout.
        workflow = Path.cwd() / ".github/workflows/ci.yml"
        definition = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)
        self.assertNotIn("concurrency", definition)
        self.assertEqual(definition["on"]["push"]["branches"], ["main"])
        pr = definition["jobs"]["pr"]
        self.assertEqual(pr["timeout-minutes"], "5")
        self.assertEqual(pr["concurrency"]["cancel-in-progress"], "true")
        self.assertIn("pull_request.number", pr["concurrency"]["group"])
        self.assertEqual(definition["on"]["pull_request"]["branches"], ["main"])
        self.assertIn("synchronize", definition["on"]["pull_request"]["types"])
        self.assertFalse(any(v == "write" for v in definition["permissions"].values()))
        self.assertIn("pull_request.base.sha", str(pr["steps"]))
        self.assertNotIn("continue-on-error", pr)
        self.assertFalse(any(step.get("continue-on-error") == "true" for step in pr["steps"]))
        checkouts = [
            step["with"] for step in pr["steps"] if step.get("uses", "").startswith("actions/checkout@")
        ]
        self.assertEqual({c["path"] for c in checkouts}, {"policy", "candidate"})
        self.assertTrue(all(c.get("persist-credentials") == "false" for c in checkouts))
        self.assertTrue(
            any(c["path"] == "policy" and "pull_request.base.sha" in c["ref"] for c in checkouts)
        )
        self.assertIn("../policy/.github/ci/pipeline.py", str(pr["steps"]))
        self.assertNotIn("concurrency", definition["jobs"]["main"])
        self.assertIn("github.sha", str(definition["jobs"]["main"]["steps"]))
        self.assertNotIn("pull_request_target", definition["on"])
        self.assertIn("evidence-", str(definition["jobs"]["main"]["steps"]))
        self.assertIn("verified-", str(definition["jobs"]["main"]["steps"]))


if __name__ == "__main__":
    unittest.main()
