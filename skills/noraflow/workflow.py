"""Plan one NoraFlow step. Only explicit checkpoints and local metrics persist state."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import sqlite3
import subprocess
import sys

HOME = Path(__file__).resolve().parent
GATE = runpy.run_path(str(HOME / "gate.py"))
ENGINEERING = runpy.run_path(str(HOME / "engineering.py"))
TEAMS = runpy.run_path(str(HOME / "teams.py"))
CHECKPOINT = runpy.run_path(str(HOME / "checkpoint.py"))
LEARNING = {"eval", "reflect", "correct", "no-prose"}
READ = {"metrics", "investigation", "research", "review", "retrospective"} | LEARNING
DEFAULTS = {
    **dict.fromkeys(READ, "answer"), "requirement": "prd", "architecture": "plan",
    "prototype": "demo", "incident": "answer", "shipping": "pr",
    "pr-maintenance": "answer", "verification": "verified",
    **dict.fromkeys(("feature", "bug-fix", "refactoring", "migration", "performance"), "verified"),
}
INSPECTION = {"verification", "shipping", "pr-maintenance"}
GOALS = {"answer", "prd", "plan", "demo", "verified", "pr", "merged"}
CHECKBOX = re.compile(r"^\s*- \[([ xX])\]\s+(.+)$", re.M)


def load_change(repo, facts):
    """Recover the record, never today's intent, proof or external permissions."""
    cid = facts["change_id"]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,120}", cid) or ".." in cid:
        raise ValueError("invalid change id")
    if subprocess.check_output(["git", "rev-parse", "--show-prefix"], cwd=repo).strip():
        raise ValueError("expected repository root")
    folder = repo / "openspec" / "changes" / cid
    if folder.resolve() != folder or (folder / "meta.yaml").is_symlink():
        raise ValueError("unsafe change path")
    try:
        import yaml
    except ImportError:
        raise ValueError("use a Python with PyYAML for --repo") from None
    try:
        meta = yaml.safe_load((folder / "meta.yaml").read_text())
    except yaml.YAMLError as exc:
        raise ValueError("invalid change metadata") from exc
    if any(meta.get(k) != facts[k] for k in ("project", "change_id")):
        raise ValueError("wrong project or change")
    if meta.get("worktree_path") and Path(meta["worktree_path"]).resolve() != repo:
        raise ValueError("worktree mismatch")
    if meta.get("branch"):
        branch = subprocess.check_output(["git", "branch", "--show-current"], cwd=repo, text=True).strip()
        if branch != meta["branch"]:
            raise ValueError("branch mismatch")
    for key in ("risk_level", "stage", "acceptance", "prd", "research", "impacts", "options",
                "spec_approved", "design_approval", "rollback_approval", "technical_decision",
                "approval_project", "approval_change_id", "approval_version", "scope_approval",
                "scope_approval_project", "scope_approval_change_id", "scope_approval_version"):
        if key in meta:
            if key in facts and facts[key] != meta[key]:
                raise ValueError("reconcile current facts with metadata: " + key)
            facts[key] = meta[key]
    saved = meta.get("workflow") or {}
    if saved.get("quality_version") is not None:
        if saved["quality_version"] != 1:
            raise ValueError("unknown quality protocol")
        facts["quality_version"] = 1
        if saved.get("playbook") and facts.get("playbook", saved["playbook"]) != saved["playbook"]:
            if facts.get("playbook") not in READ | INSPECTION:
                raise ValueError("resume with the original playbook and update the goal")
    if saved.get("playbook"):
        facts.setdefault("playbook", saved["playbook"])
    if saved.get("goal") and facts.get("playbook") != "pr-maintenance":
        facts.setdefault("goal", saved["goal"])
    if saved.get("pending_decisions"):
        if not GATE["texts"](saved["pending_decisions"]) or not GATE["texts"](facts.get("questions", [])):
            raise ValueError("invalid pending decisions")
        facts["questions"] = list(dict.fromkeys(facts.get("questions", []) + saved["pending_decisions"]))
    return folder, saved.get("playbook")


def read_plan(folder):
    names = [folder / k for k in ("proposal.md", "design.md", "tasks.md")]
    specs = sorted((folder / "specs").rglob("*.md"))
    if not specs or any(not p.is_file() for p in names):
        return None, []
    files = {}
    for path in names + specs:
        if path.resolve() != path:
            raise ValueError("unsafe design path")
        files[str(path.relative_to(folder))] = path.read_text()
    return GATE["design_digest"](files), CHECKBOX.findall(files["tasks.md"])


def decision(facts, folder, digest):
    """Validate before proposing a record. The caller persists it and re-enters."""
    cid = facts["change_id"]
    result = subprocess.run(["openspec", "validate", cid, "--strict", "--no-interactive"],
                            cwd=folder.parents[2], env=dict(os.environ, OPENSPEC_TELEMETRY="0"),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
    if result.returncode or read_plan(folder)[0] != digest:
        return dict(next="spec", reason="strict validation failed or plan changed", report=result.stdout)
    return dict(next="record-decision", technical_decision=dict(
        source="delegated", project=facts["project"], change_id=cid, version=facts["draft"]["version"],
        digest=digest, validation="passed"))


def current_revision(repo):
    """Include unstaged and new files in local proof without staging user changes."""
    def files(*args):
        return subprocess.check_output(["git", "ls-files", "-z", *args], cwd=repo)

    index = GATE["index_digest"](files("-s"))
    dirty = set(files("--modified", "--others", "--exclude-standard").split(b"\0"))
    dirty.difference_update((b"", b".noraflow/delivery.json"))
    if not dirty:
        return index
    h = hashlib.sha256(index.encode())
    for name in sorted(dirty):
        path = repo / os.fsdecode(name)
        if path.parent.resolve() != path.parent:
            raise ValueError("unsafe working tree path")
        h.update(name + b"\0")
        if path.is_symlink():
            h.update(b"link:" + os.fsencode(os.readlink(path)) + b"\0")
        elif path.is_file():
            h.update(str(path.stat().st_mode).encode() + b"\0")
            content = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    content.update(block)
            h.update(content.digest())
        elif not path.exists():
            h.update(b"deleted")
        else:
            raise ValueError("check nested repository or special file before verification")
    return "worktree:" + h.hexdigest()


def verified(facts):
    ledger = facts.get("verification") or {}
    draft = facts.get("draft") or {}
    return (
        facts.get("review_passed") is True
        and facts.get("revision") and facts["revision"] == ledger.get("revision")
        and ledger.get("version") == draft.get("version")
        and set(ledger.get("required", {})) == set(draft.get("ids", []))
        and GATE["proof"](ledger)["ready"]
    )


def finish(facts, goal):
    if not verified(facts):
        return dict(next="verify")
    if goal == "verified":
        return dict(next="done")
    grants = facts.get("permissions", {})
    steps = [("pushed", "push"), ("pr_open", "open_pr")]
    if goal == "merged":
        steps.append(("merged", "merge"))
    for observed, action in steps:
        if facts.get(observed) is True:
            continue
        if grants.get(action) is not True:
            return dict(next="request-permission", action=action)
        if action == "merge" and facts.get("merge_checks_passed") is not True:
            return dict(next="check-pr")
        return dict(next=action)
    return dict(next="done")


def advance(facts, book, goal, folder, original):
    if goal == "answer":
        return GATE["route"](dict(facts, mode="read"))
    if goal == "demo":
        return GATE["route"](dict(facts, mode="demo"))
    if goal == "plan":
        facts["plan_only"] = True
    if goal == "prd":
        facts["prd_only"] = True
    gate = GATE["route"](facts)
    step = gate["next"]
    if step in ("blocked", "read", "demo"):
        return gate
    subject = original if original and book in INSPECTION else book
    tier = facts.get("tier", facts.get("risk_level", "L2"))
    if step != "ask" and (subject in ("bug-fix", "incident", "performance") or "diagnosis" in facts):
        issue = ENGINEERING["diagnosis"](facts.get("diagnosis", {}), tier)
        if issue:
            return issue
    if step not in ("approve-design", "build", "mechanical"):
        return gate
    if book in INSPECTION and step == "approve-design":
        return gate
    progress = {}
    if tier != "L1":
        if not folder:
            if step == "build":
                return dict(next="load-change")
            return dict(next="spec") if GATE["delegated"](facts) else gate
        digest, tasks = read_plan(folder)
        if not digest or not tasks:
            if book in INSPECTION:
                return dict(next="blocked", reason="missing implementation plan")
            return dict(next="spec")
        saved = facts.get("technical_decision")
        if step == "approve-design":
            if not saved and GATE["delegated"](facts) and not facts.get("spec_approved") and not facts.get("design_approval"):
                return decision(facts, folder, digest)
            return gate
        if saved and saved["digest"] != digest:
            return dict(next="blocked" if book in INSPECTION else "spec",
                        reason="recheck scope and invalidate stale decision")
        pending = [task for mark, task in tasks if mark == " "]
        progress = dict(completed=len(tasks)-len(pending), total=len(tasks))
        complete = not pending
        if pending:
            progress["current_task"] = pending[0]
    else:
        complete = facts.get("implementation_complete") is True
    if book in INSPECTION and not complete:
        return dict(next="blocked", reason="implementation incomplete")
    if facts.get("repair_needed") is True:
        if book in INSPECTION or facts.get("repair_in_scope") is not True:
            return dict(next="reassess")
        return dict(next="debug", progress=progress)
    if complete:
        if folder:
            facts["revision"] = current_revision(folder.parents[2])
        revision = facts.get("revision")
        if subject == "performance":
            measurement = facts.get("benchmark", {})
            if not measurement.get("candidate"):
                return dict(next="measure", revision=revision)
            result = ENGINEERING["benchmark"](measurement, revision)
            if not result["accepted"]:
                action = "next-experiment" if result["remaining"] else "reassess"
                return dict(next=action, benchmark=result, revision=revision)
            progress["benchmark"] = result
        elif "diagnosis" in facts and not ENGINEERING["regression"](facts["diagnosis"], revision):
            return dict(next="reproduce", revision=revision)
        if facts.get("quality_version") and facts.get("review") is None:
            return dict(next="verify", progress=progress, revision=revision)
        return dict(finish(facts, goal), progress=progress, revision=revision)
    if subject == "performance":
        measurement = facts.get("benchmark", {})
        if not measurement.get("baseline"):
            return dict(next="measure-baseline", progress=progress)
        ENGINEERING["samples"](measurement["baseline"])
    return dict(next=step, progress=progress)


def apply_evidence(facts, step, auto, host, folder, hybrid, checkpoint):
    action, book = step["next"], facts["playbook"]
    team = facts.get("team")
    if team is not None:
        if not isinstance(team, dict):
            raise ValueError("invalid team")
        if team.get("stop") is True:
            return dict(next="cancel", reason="cancel outstanding workers; discard late reports")
    if action == "blocked" or facts.get("mode") == "explain":
        return step
    if step["next"] in ("debug", "reassess") and (team or checkpoint):
        return dict(next="reconcile-team", reason="settle outstanding workers before repair")
    report = facts.get("review")
    if folder and "revision" not in step and (team or report or ((auto or hybrid) and book=="review")):
        facts["revision"] = current_revision(folder.parents[2])
    if action in ("read", "verify", "done", "request-permission", "push", "open_pr", "check-pr", "merge"):
        if report is not None:
            result = ENGINEERING["review"](report, facts.get("revision"))
            step["review"] = result
            if not result["passed"] and action != "read":
                return dict(next="review-evidence" if result["pending"] else "reassess", review=result)
    delivery = action in ("done", "push", "open_pr", "merge", "request-permission", "check-pr")
    phase = "verify" if delivery else action
    strategies = TEAMS["choices"](book, phase)
    if not strategies:
        return step
    choice, reason = TEAMS["POLICY"]["policy"](facts, phase, auto, hybrid)
    if auto and not delivery:
        step["strategies"] = strategies
    if auto or hybrid:
        step["recommendation"] = choice
        step["delegation_reason"] = reason
    if not host or choice == "serial":
        if (team and (team.get("events") or team.get("append"))) or (checkpoint and not (auto or hybrid)):
            return dict(next="cancel", reason="stop old workers before switching to serial")
    if choice == "serial":
        if team is not None or hybrid or auto:
            step["delegation"] = "serial"
        return step
    if delivery and choice != "hybrid":
        if team is not None or checkpoint:
            return dict(next="blocked", reason="close the team round before delivery")
        return step
    if choice == "hybrid":
        if not host:
            return dict(next="review-unavailable", reason="independent reviewer requires a native host")
        if not all(TEAMS["label"](facts.get(k)) for k in ("revision","project","change_id")):
            return dict(next="prepare-review", reason="bind project, change_id and actual revision")
        team = TEAMS["POLICY"]["reviewer"](facts, team)
        strategies = ["hybrid"]
        step["strategies"] = strategies
    elif not host:
        return dict(step, delegation="serial", reason="no native agent tool")
    elif team is None:
        return dict(step, next="prepare-team", strategy=choice)
    elif choice != "manual":
        if team.get("strategy", choice) != choice:
            raise ValueError("workload and chosen team strategy disagree")
        team = dict(team, strategy=choice)
    if "append" in team and not checkpoint:
        raise ValueError("append requires --checkpoint")
    result = CHECKPOINT["coordinate"](TEAMS["coordinate"],checkpoint,team,facts,phase,host,strategies)
    step["delegation"] = result["strategy"]
    step["team"] = result
    if result["next"] != "team-complete":
        step.pop("action",None)
        step["next"] = result["next"]
    if "findings" in result:
        audit = dict(revision=facts["revision"], findings=result["findings"], checks=team.get("checks", {}))
        step["review"] = ENGINEERING["review"](audit, facts["revision"])
        if step["review"]["pending"]:
            step["next"] = "review-evidence"
        elif step["review"]["blockers"] and action != "read":
            step["next"] = "reassess"
    if delivery and step["next"] != action:
        step.pop("action",None)
    return step


def plan(data, auto=False, repo=None, host=None, observed=None, hybrid=False, checkpoint=None):
    if not isinstance(data, dict):
        raise ValueError("expected JSON object")
    if hybrid and auto:
        raise ValueError("select only one execution mode")
    facts = dict(data)
    if facts.get("playbook") == "metrics" or (
        facts.get("playbook") == "eval" and (facts.get("learning") or {}).get("action") == "metrics"
    ):
        result = dict(next="read", playbook="metrics", goal="answer", guide="playbooks/metrics.md",
                      execution_mode="guided", principles=["explain-the-number"])
        if observed is not None and facts.get("mode") != "explain":
            result["metrics"] = runpy.run_path(str(HOME / "metrics.py"))["report"](
                facts.get("days",14), facts.get("project"), facts.get("client"),
                facts.get("change_id") if facts.get("playbook") == "metrics" else None, facts.get("details") is True)
        return result
    if facts.get("playbook") in LEARNING:
        book = facts["playbook"]
        result = dict(next="read", playbook=book, goal="answer", guide=f"playbooks/{book}.md",
                      execution_mode="autonomous" if auto else "guided",
                      principles=["verify-before-accepting", "encode-lessons"])
        if "learning" in facts and facts.get("mode") != "explain":
            run = runpy.run_path(str(HOME / "learning.py"))["run"]
            result["learning"] = run(book, facts["learning"], repo.resolve() if repo else None)
        return result
    folder, original = load_change(repo.resolve(), facts) if repo else (None, None)
    book = facts["playbook"]
    if observed is not None:
        observed.update(facts)
    goal = facts.get("goal", DEFAULTS[book])
    if goal not in GOALS:
        raise ValueError("unknown goal")
    limit = (facts.get("acceptance") or {}).get("authorization")
    if facts.get("prd_only") is True or book == "requirement" or limit == "prd":
        goal = "prd" if goal != "answer" else goal
    elif facts.get("plan_only") is True or limit == "plan":
        if goal not in ("answer", "prd"):
            goal = "plan"
    if book == "prototype" and goal not in ("answer", "demo"):
        goal = "answer"
    if book in READ or facts.get("mode") in ("read", "explain") or facts.get("read_only") is True:
        goal = "answer"
    if book == "verification" and goal in ("pr", "merged"):
        goal = "verified"
    facts["goal"] = goal
    result = advance(facts, book, goal, folder, original)
    rules = ENGINEERING["principles"](book, result["next"])
    if original and book in INSPECTION:
        rules.extend(ENGINEERING["principles"](original, result["next"]))
        result["source_playbook"] = original
    result = apply_evidence(facts, result, auto, host, folder, hybrid, checkpoint)
    if "team" in result:
        rules += ["separate-shared-state", "verify-before-accepting"]
    if (result["next"] == "done" or book == "retrospective") and facts.get("mode") != "explain":
        if book == "retrospective" and observed is not None and result["next"] == "read":
            try:
                metrics = runpy.run_path(str(HOME / "metrics.py"))
                if metrics["enabled"]() and facts.get("metrics_off") is not True:
                    report = metrics["report"](project=facts.get("project"))
                    result["metrics"] = {k:report[k] for k in ("days", "summary", "p4")}
            except (OSError, sqlite3.Error, ValueError):
                result["metrics"] = {"status":"unavailable"}
        feedback = facts.get("feedback", {})
        if feedback:
            run = runpy.run_path(str(HOME / "learning.py"))["run"]
            result["feedback"] = {kind:run(kind, feedback[kind]) for kind in ("reflect", "correct")
                                  if kind in feedback}
        result["follow_up"] = ["reflect", "correct", "no-prose", "eval"]
    result["principles"] = list(dict.fromkeys(rules))
    return dict(result, playbook=book, goal=goal, execution_mode="hybrid" if hybrid else "autonomous" if auto else "guided",
                guide="playbooks/" + book + ".md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--repo", type=Path, help="read the matching OpenSpec change in this worktree")
    parser.add_argument("--checkpoint", help="private local journal key for a team round")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--hybrid", action="store_true", help="parent implements, one native reviewer checks")
    modes.add_argument("--auto", action="store_true", help="current user explicitly selected C for this task")
    parser.add_argument("--host", choices=["codex", "claude"], help="only with available native agent tools")
    parser.add_argument("--json", help="inline non-sensitive JSON instead of stdin")
    args = parser.parse_args()
    observed = {}
    try:
        request = json.loads(args.json) if args.json is not None else json.load(sys.stdin)
        response = plan(request, args.auto, args.repo, args.host, observed, args.hybrid, args.checkpoint)
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError, OSError, sqlite3.Error, subprocess.SubprocessError) as exc:
        response = dict(next="blocked", reason=str(exc))
    if observed and response.get("playbook") and not os.getenv("CI") and os.getenv("NORAFLOW_METRICS") != "off":
        try:
            runpy.run_path(str(HOME / "metrics.py"))["capture"](observed, response)
        except Exception as exc:
            # Observability must never grant, deny or interrupt a workflow action.
            print("NoraFlow metrics unavailable: " + type(exc).__name__, file=sys.stderr)
    print(json.dumps(response, ensure_ascii=False))
    sys.exit(1 if response["next"] == "blocked" else 0)
