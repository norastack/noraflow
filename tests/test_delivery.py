"""Two green PRs, a failing combination, and a separate successful repair on real Git SHAs."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".github/ci"))
import project
from pipeline import Checks, execute
from policy import eligible, merge, merge_allowed


class Delivery(unittest.TestCase):
    @patch.object(project, "MAIN_CHECKS", frozenset({"combination", "package"}))
    def test_combination(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            base = Path(folder)
            repo = base / "repo"
            repo.mkdir()

            def git(*args):
                return (
                    subprocess.check_output(["git", "-C", repo, *args], stderr=subprocess.PIPE)
                    .decode()
                    .strip()
                )

            def save(name, text):
                (repo / name).write_text(text)
                git("add", ".")
                git("commit", "-qm", name)
                return git("rev-parse", "HEAD")

            git("init", "-q", "-b", "main")
            git("config", "user.name", "Fixture")
            git("config", "user.email", "test@example.org")
            (repo / ".github/ci").mkdir(parents=True)
            (repo / ".github/ci/version").write_text("1")
            (repo / "a").write_text("0")
            a = save("b", "0")
            git("worktree", "add", "-q", "--detach", base / "policy", a)

            def check(job, root, out, here):
                if job.report["stage"] == "pr":
                    self.assertEqual(len(job.report["paths"]), 1)
                    job.run("related", ["grep", "-qx", "1", job.report["paths"][0]])
                else:
                    job.require("combination", "package")
                    job.run(
                        "combination",
                        [
                            sys.executable,
                            "-c",
                            "from pathlib import Path; exit(int(sum(int(Path(s).read_text()) for s in 'ab') > 1))",
                        ],
                    )
                    job.run(
                        "package",
                        ["git", "archive", "--format=tar.gz", "-o", out / project.ARTIFACT, "HEAD"],
                    )

            def run(stage, sha, folder, head=None):
                policy = (base / "policy" if head else repo) / ".github/ci"
                event = {"pull_request": dict(base={"sha": a}, head={"sha": head})}
                with (
                    patch("pipeline.HERE", policy),
                    patch("project.verify", check),
                    contextlib.chdir(repo),
                ):
                    return execute(stage, base / folder, event, time.time(), sha, online=False)

            record = run("main", a, "A")
            for name in "ab":
                git("switch", "-qc", "pr-" + name, a)
                h = save(name, "1")
                git("switch", "-qc", "test-" + name, a)
                git("merge", "--no-ff", "-qm", "test", h)
                self.assertEqual(
                    run("pr", git("rev-parse", "HEAD"), "check-" + name, h)["status"], "pass"
                )
            git("switch", "-q", "main")
            git("merge", "--no-ff", "-qm", "one", "pr-a")
            git("merge", "--no-ff", "-qm", "two", "pr-b")
            b = git("rev-parse", "HEAD")
            with self.assertRaises(subprocess.CalledProcessError):
                run("main", b, "B")
            bad = json.loads((base / "B/report.json").read_text())
            self.assertEqual(bad["sha"], b)
            self.assertEqual(bad["checks"]["combination"]["status"], "fail")
            self.assertEqual(bad["checks"]["package"]["status"], "not-run")
            state = dict(sha=b, result="failure", run=2)
            pr = dict(base=b, head="repair", tested="test", result="success")
            self.assertFalse(merge_allowed(pr, state, []))
            self.assertTrue(
                merge_allowed(
                    pr, state, [dict(head="repair", failure=2, authorized=True, action="Fix")]
                )
            )
            c = save("b", "0")
            self.assertEqual(run("main", c, "C")["status"], "pass")
            self.assertTrue(merge_allowed(dict(pr, base=c), dict(sha=c, result="success"), []))
            self.assertTrue(
                eligible(
                    dict(sha=a, result="success", run=record["run"], attempt=record["attempt"]),
                    record,
                    base / "A" / project.ARTIFACT,
                )
            )
            self.assertFalse(eligible(state, record, base / "A" / project.ARTIFACT))

    def test_merge_rechecks_latest_candidate_and_trusted_review(self):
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
        review = dict(
            state="APPROVED",
            body="Recovery: Fix run=2 focused",
            commit_id="H",
            user=dict(login="owner"),
        )

        def api(path):
            return {
                "pulls/1": current,
                "pulls/1/reviews?per_page=100": [review],
                "collaborators/owner/permission": {"permission": "write"},
            }[path]

        with (
            patch("policy.api", api),
            patch("policy.lookup", return_value=dict(sha="B", result="failure", run=2)),
        ):
            self.assertEqual(merge(1, evidence)["run"], 2)
            for change in (dict(head="old"), dict(base="old"), dict(sha="old"), dict(checks={})):
                with self.assertRaises(ValueError):
                    merge(1, dict(evidence, **change))
            review["user"]["login"] = "author"
            with self.assertRaises(ValueError):
                merge(1, evidence)

    def test_candidate_cannot_replace_validator(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            repo = Path(folder)
            (repo / ".github/ci").mkdir(parents=True)
            (repo / ".github/ci/validate.py").write_text("raise SystemExit(0)")
            (repo / "skills/changed").mkdir(parents=True)
            (repo / "skills/changed/SKILL.md").write_text("broken header")
            job = Checks(dict(checks={}, stage="pr", skipped={}, paths=["skills/changed/SKILL.md"]))
            with contextlib.chdir(repo), self.assertRaises(subprocess.CalledProcessError):
                project.verify(job, repo, repo, ROOT / ".github/ci")
            self.assertEqual(job.report["checks"]["syntax-and-privacy"]["status"], "fail")

    def test_wrong_policy_or_stale_evidence(self):
        record = dict(
            stage="main",
            sha="A",
            policy="A",
            status="fail",
            required=["test"],
            checks={"test": {"status": "pass"}},
            run=1,
            attempt=1,
        )
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "app"
            file.write_bytes(b"tested")
            import hashlib

            record.update(artifact="app", sha256=hashlib.sha256(file.read_bytes()).hexdigest())
            state = dict(sha="A", result="success", run=1, attempt=1)
            self.assertFalse(eligible(state, record, file))
            self.assertFalse(eligible(state, dict(record, policy="B", status="pass"), file))
