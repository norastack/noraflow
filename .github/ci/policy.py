"""Read-only merge and release decisions. Run with the protected policy revision."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import project


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def complete(required, checks):
    return (
        isinstance(required, list)
        and bool(required)
        and len(set(required)) == len(required)
        and all(
            checks.get(k, {}).get("status") == "pass" and checks[k].get("exit", 0) == 0
            for k in required
        )
    )


def main_state(sha, runs):
    # Look up the actual target commit, never the most recently finished job.
    matches = [
        r for r in runs if r["head_sha"] == sha and r["event"] == "push" and r["head_branch"] == "main"
    ]
    if not matches:
        return dict(sha=sha, result="missing")
    failures = [r for r in matches if r["conclusion"] in ("failure", "timed_out")]
    record = max(failures or matches, key=lambda r: (r["id"], r["run_attempt"]))
    result = record["conclusion"] if record["status"] == "completed" else "pending"
    return dict(sha=sha, result=result, run=record["id"], attempt=record["run_attempt"])


def merge_allowed(pr, state, approvals):
    if (
        not pr.get("tested")
        or not pr.get("head")
        or pr["base"] != state["sha"]
        or pr["result"] != "success"
    ):
        return False
    if state["result"] == "success":
        return True
    return state["result"] in ("failure", "timed_out") and any(
        a["authorized"] is True
        and a["head"] == pr["head"]
        and a["failure"] == state["run"]
        and a["action"] in ("Fix", "Revert")
        for a in approvals
    )


def verified_main(state, record):
    # The protected policy defines the minimum, not the evidence being checked.
    return (
        state["result"] == "success"
        and record.get("stage") == "main"
        and record.get("status") == "pass"
        and not record.get("simulation")
        and record.get("policy") == state["sha"]
        and all(record.get(k) == state[k] for k in ("run", "attempt", "sha"))
        and record.get("artifact") == project.ARTIFACT
        and re.fullmatch("[0-9a-f]{64}", record.get("sha256", "")) is not None
        and complete(record.get("required", []), record.get("checks", {}))
        and project.MAIN_CHECKS.issubset(record["required"])
        and all(record["checks"][k].get("exit") == 0 for k in record["required"])
    )


def eligible(state, record, file):
    return (
        verified_main(state, record)
        and file.name == record["artifact"]
        and file.is_file()
        and not file.is_symlink()
        and digest(file) == record["sha256"]
    )


def api(path, *, timeout=12):
    repo = os.environ["GITHUB_REPOSITORY"]
    return json.loads(
        subprocess.check_output(["gh", "api", "repos/" + repo + "/" + path], timeout=timeout)
    )


def lookup(sha, fetch=None):
    fetch = fetch or api
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("expected exact commit SHA")
    runs = fetch(f"actions/workflows/ci.yml/runs?event=push&branch=main&head_sha={sha}&per_page=100")
    all_runs = runs["workflow_runs"]
    if len(all_runs) != runs["total_count"]:
        raise ValueError("incomplete main history")
    for run in list(all_runs):
        for attempt in range(1, run["run_attempt"]):
            all_runs.append(fetch(f"actions/runs/{run['id']}/attempts/{attempt}"))
    return main_state(sha, all_runs)


def recovery(number, author, fetch):
    reviews = fetch(f"pulls/{number}/reviews?per_page=100")
    if len(reviews) == 100:
        raise ValueError("review history incomplete")
    latest = {}
    for review in reviews:
        if review["state"] != "COMMENTED":
            latest[review["user"]["login"]] = review
    for login, review in latest.items():
        if login == author or review["state"] != "APPROVED":
            continue
        # A maintainer attests the reviewed diff is focused on this failure.
        match = re.fullmatch(
            r"Recovery: (Fix|Revert) run=(\d+) focused", (review["body"] or "").strip()
        )
        if match and fetch(f"collaborators/{login}/permission")["permission"] in (
            "admin",
            "maintain",
            "write",
        ):
            yield dict(
                action=match[1], failure=int(match[2]), head=review["commit_id"], authorized=True
            )


def current_pr(pr, record):
    if (
        pr["state"] != "open"
        or pr["base"]["ref"] != "main"
        or pr["base"]["sha"] != record["base"]
        or pr["head"]["sha"] != record["head"]
        or pr["merge_commit_sha"] != record["sha"]
    ):
        raise ValueError("stale or unmergeable PR")
    return pr


def merge(number, record, remaining=None):
    def fetch(path):
        if remaining is None:
            return api(path)
        return api(path, timeout=min(12, remaining()))

    pr = current_pr(fetch(f"pulls/{number}"), record)
    state = lookup(record["base"], fetch)
    if state["result"] == "success":
        timeout = min(20, remaining()) if remaining else 20
        if not verified_main(state, read_record(state, timeout=timeout)):
            raise ValueError("missing or incomplete main verification evidence")
    approved = recovery(number, pr["user"]["login"], fetch)
    if not merge_allowed(
        dict(
            base=record["base"],
            head=record["head"],
            tested=record["sha"],
            result="success" if complete(record["required"], record["checks"]) else "failure",
        ),
        state,
        approved,
    ):
        raise ValueError(f"merge frozen: {state}")
    # Waiting for history and evidence must not authorize a superseded commit.
    current_pr(fetch(f"pulls/{number}"), record)
    return state


def read_record(state, *, timeout=20):
    # Only fetch the report published by this main run. Never trust a candidate sidecar.
    with tempfile.TemporaryDirectory() as folder:
        name = f"evidence-{state['run']}-{state['attempt']}"
        subprocess.run(
            [
                "gh",
                "run",
                "download",
                str(state["run"]),
                "--repo",
                os.environ["GITHUB_REPOSITORY"],
                "--name",
                name,
                "--dir",
                folder,
            ],
            check=True,
            timeout=timeout,
        )
        report = Path(folder) / "report.json"
        if report.is_symlink() or not report.is_file():
            raise ValueError("missing trusted report")
        return json.loads(report.read_text())


def release(sha, file):
    state = lookup(sha)
    if state["result"] != "success":
        raise ValueError(f"no successful main record: {state}")
    record = read_record(state)
    if not eligible(state, record, file):
        raise ValueError("artifact or evidence mismatch")
    print("Eligible for review only", sha, file.name, record["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check eligibility without deploying")
    parser.add_argument("sha")
    parser.add_argument("artifact", type=Path)
    args = parser.parse_args()
    release(args.sha, args.artifact)
