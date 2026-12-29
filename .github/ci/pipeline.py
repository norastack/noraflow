"""One wall clock and one report per candidate. This file runs from the target checkout."""

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from policy import complete, digest, merge

HERE = Path(__file__).resolve().parent


def git(root, *args, remaining=None):
    budget = remaining() if remaining else None
    return subprocess.check_output(
        ["git", "-C", root, *args], timeout=min(15, budget) if budget is not None else 15
    ).decode()


def scope(root, base, head, tested, remaining=None):
    ancestor = git(root, "merge-base", "--all", base, head, remaining=remaining).strip()
    if not ancestor or "\n" in ancestor:
        raise ValueError("missing or ambiguous merge base")
    paths = set()
    for left, right in [(ancestor, head), (base, tested)]:
        raw = git(
            root, "diff", "--no-renames", "--name-only", "-z", left, right, "--", remaining=remaining
        )
        paths.update(filter(None, raw.split("\0")))
    if not paths:
        raise ValueError("empty PR difference")
    return dict(base=base, ancestor=ancestor, head=head, paths=sorted(paths))


class Checks:
    def __init__(self, report, deadline=None):
        self.report = report
        self.deadline = deadline

    def remaining(self):
        if self.deadline is None:
            return None
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("PR total budget exhausted")
        return left

    def require(self, *names):
        for name in names:
            if name not in self.report.setdefault("required", []):
                self.report["required"].append(name)
                self.report["checks"][name] = dict(status="not-run", reason="previous step incomplete")

    def run(self, name, cmd, *, data=None, cwd=None, capture=False, expect_empty=False):
        self.require(name)
        if self.report["checks"][name]["status"] != "not-run":
            raise ValueError("duplicate check: " + name)
        row = dict(status="fail", command=list(map(str, cmd)))
        self.report["checks"][name] = row
        print("::group::" + name, flush=True)
        start = time.monotonic()
        try:
            self.remaining()
            env = {
                k: v
                for k, v in os.environ.items()
                if k
                not in (
                    "GH_TOKEN",
                    "GITHUB_TOKEN",
                    "GITHUB_ENV",
                    "GITHUB_PATH",
                    "GITHUB_OUTPUT",
                    "GITHUB_STEP_SUMMARY",
                )
            }
            with subprocess.Popen(
                cmd,
                start_new_session=True,
                env=env,
                cwd=cwd,
                stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE if capture or expect_empty else None,
            ) as proc:
                try:
                    out, _ = proc.communicate(data, timeout=self.remaining())
                except (TimeoutError, subprocess.TimeoutExpired):
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait()
                    raise TimeoutError("PR total budget exhausted in " + name) from None
                row["exit"] = proc.returncode
                if expect_empty and out:
                    row["reason"] = out.decode(errors="replace")[:2000]
                    raise ValueError(f"{name} reported files: {row['reason']}")
                if proc.returncode:
                    if capture:
                        print(out.decode(errors="replace"))
                    raise subprocess.CalledProcessError(proc.returncode, cmd)
            self.remaining()
            row["status"] = "pass"
            return out
        except TimeoutError:
            row["status"] = "timeout"
            raise
        finally:
            row["seconds"] = round(time.monotonic() - start, 3)
            print("::endgroup::", flush=True)


def execute(stage, out, event, started, sha, online=True):
    import project

    root = Path.cwd()
    pr = stage == "pr"
    elapsed = max(0, time.time() - started)
    out.mkdir(parents=True, exist_ok=True)
    report = dict(
        stage=stage,
        sha=sha,
        run=int(os.getenv("GITHUB_RUN_ID", "0")),
        attempt=int(os.getenv("GITHUB_RUN_ATTEMPT", "1")),
        status="fail",
        checks={},
        required=[],
        skipped={},
        setup_seconds=round(elapsed, 3),
        log=os.getenv("GITHUB_SERVER_URL", "local")
        + "/"
        + os.getenv("GITHUB_REPOSITORY", "fixture")
        + "/actions/runs/"
        + os.getenv("GITHUB_RUN_ID", "0"),
    )
    job = Checks(report, time.monotonic() + 300 - elapsed if pr else None)
    try:
        if git(root, "rev-parse", "HEAD", remaining=job.remaining).strip() != sha or git(
            root, "status", "--porcelain", remaining=job.remaining
        ):
            raise ValueError("expected a clean checkout of the tested revision")
        if pr:
            info = event["pull_request"]
            base, head = info["base"]["sha"], info["head"]["sha"]
            if git(root, "show", "-s", "--format=%P", sha, remaining=job.remaining).split() != [
                base,
                head,
            ]:
                raise ValueError("merge parents differ from PR base and head")
            report.update(scope(root, base, head, sha, remaining=job.remaining))
            if not online:
                report["simulation"] = True
        else:
            report["paths"] = sorted(filter(None, git(root, "ls-files", "-z").split("\0")))
        report["policy"] = git(HERE, "rev-parse", "HEAD", remaining=job.remaining).strip()
        if report["policy"] != report.get("base", sha):
            raise ValueError("untrusted policy revision")
        job.remaining()
        if pr:
            job.run("whitespace", ["git", "diff", "--check", base, "HEAD"])
            # Enforce the target version even if the PR edits both the workflow and its tests.
            if ".github/workflows/ci.yml" in report["paths"]:
                job.run(
                    "trusted-workflow",
                    [sys.executable, "-B", HERE / "test_policy.py", "Policy.test_job_contract"],
                )
        project.verify(job, root, out, HERE)
        if not complete(report["required"], report["checks"]):
            raise ValueError("required checks incomplete")
        if pr and online:
            report["main"] = merge(event["number"], report, remaining=job.remaining)
        if not pr:
            if not project.MAIN_CHECKS.issubset(report["required"]):
                raise ValueError("missing checks required by project policy")
            file = out / project.ARTIFACT
            if not file.is_file() or file.is_symlink() or not file.stat().st_size:
                raise ValueError("missing tested artifact")
            report.update(artifact=file.name, sha256=digest(file))
        job.remaining()
        report["status"] = "pass"
    except Exception as exc:
        report["error"] = str(exc)
        if isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)):
            report["status"] = "timeout"
        raise
    finally:
        report["seconds"] = round(time.time() - started, 3)
        if pr and report["seconds"] > 300:
            report["status"] = "timeout"
        text = json.dumps(report, indent=2)
        (out / "report.json").write_text(text + "\n")
        print(text, flush=True)
    if report["status"] != "pass":
        raise TimeoutError("total PR budget exceeded")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("pr", "main"))
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    execute(
        args.stage,
        args.out.resolve(),
        json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()),
        float(os.environ["CI_STARTED"]),
        os.environ["GITHUB_SHA"],
    )
