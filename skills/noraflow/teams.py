"""Create bounded host-native work orders. This module never runs a shell or a model."""
import hashlib
import json
from pathlib import PurePosixPath, Path
import re
import runpy

POLICY = runpy.run_path(str(Path(__file__).with_name("delegation.py")))

STEPS = ("read", "diagnose", "research", "spec", "plan", "build", "verify")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def label(value):
    return isinstance(value, str) and bool(value.strip())


def key(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]


def choices(book, step):
    if step not in STEPS:
        return []
    if book == "review" or step == "verify":
        return ["interrogate", "swarm"]
    if book in ("architecture", "prototype") or step in ("spec", "plan"):
        return ["arena", "swarm", "interrogate"]
    return ["swarm", "arena", "interrogate"]


def owners(units, strategy, write):
    require(isinstance(units,list), "invalid work orders")
    if strategy == "hybrid":
        require(len(units) == 1, "hybrid requires one reviewer")
    else:
        require(len(units) >= 2, "at least two workers required")
    jobs, paths = {}, []
    for unit in units:
        name = unit["id"]
        require(re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", name) and name not in jobs, "invalid worker id")
        require(label(unit.get("task")), "missing worker task")
        deps = unit.get("after", [])
        require(isinstance(deps, list) and all(d in jobs for d in deps), "order jobs after dependencies")
        require(not deps or strategy == "swarm", "candidates and reviewers must be independent")
        writes = unit.get("writes", [])
        require(isinstance(writes, list) and (not writes or (write and strategy in ("swarm","arena"))),
                "this phase does not allow writing")
        for name_ in writes:
            require(label(name_) and not any(x in name_ for x in ("\\", ":", "*", "?", "[", "]", "\0")),
                    "use literal repo-relative paths")
            path = PurePosixPath(name_.casefold())
            require(not path.is_absolute() and path.parts and ".." not in path.parts
                    and ".git" not in path.parts and str(path) == name_.casefold(), "unsafe write scope")
            if strategy == "swarm":
                require(all(path != old and old not in path.parents and path not in old.parents for old in paths),
                        "overlapping owners; split scopes or serialize in separate rounds")
            paths.append(path)
        jobs[name] = dict(task=unit["task"], after=deps, writes=writes)
    if strategy == "arena":
        require(all(job == next(iter(jobs.values())) for job in jobs.values()),
                "arena requires identical briefs and separate outputs")
    return jobs


def arena(team, reports, run, workers):
    rubric = team["rubric"]
    panels = team.get("scores", {})
    if not panels:
        return dict(next="cross-judge", rubric=rubric)
    require(panels["run"] == run and label(panels["judge"]) and panels["judge"] not in workers,
            "use an independent judge on this round")
    totals = {}
    for role in ("parent", "judge_scores"):
        scores = panels[role]
        require(scores.keys() == reports.keys(), "score every candidate")
        require(all(len(row) == len(rubric) and all(type(v) is int and 0 <= v <= 5 for v in row)
                    for row in scores.values()), "score each criterion 0..5")
        totals[role] = {k: sum(row) for k, row in scores.items()}
    choice = team.get("selection", {})
    if not choice:
        return dict(next="synthesize", totals=totals)
    require(choice["base"] in reports and choice["run"] == run and label(choice.get("reason"))
            and label(choice.get("grafts")) and label(choice.get("verification")),
            "explain selection, grafts and verification of the synthesis")
    return dict(next="team-complete", totals=totals, selection=choice)


def coordinate(team, facts, step, host, strategies):
    """Recompute the round from the original brief and append-only host events."""
    strategy = team.get("strategy", strategies[0])
    require(strategy in strategies, "strategy cannot run in this phase")
    require(all(label(facts.get(k)) for k in ("project", "change_id", "revision")),
            "bind the project, change and current revision")
    require(label(team.get("objective")) and label(team.get("check")), "define goal and completion check")
    cap = team.get("limit", 3)
    require(type(cap) is int and 1 <= cap <= 3, "limit must be 1..3")
    jobs = owners(team["units"], strategy, step == "build")
    if strategy == "hybrid":
        cap = 1
    rubric = team.get("rubric", [])
    if strategy == "arena":
        require(isinstance(rubric, list) and 3 <= len(rubric) <= 6 and all(map(label, rubric))
                and len(set(rubric)) == len(rubric), "freeze 3..6 distinct criteria")
    scope = {k:facts.get(k) for k in ("project", "change_id", "revision", "draft", "playbook", "goal")}
    run = key([scope, host, strategy, step, jobs, team["objective"], team["check"], rubric])
    budget = team.get("budget", {})
    require(isinstance(budget,dict), "invalid team budget")
    fixed = {k:v for k,v in budget.items() if k != "spent"}
    race = team.get("race")
    require(race is None or (strategy == "arena" and race == "first-verified"), "invalid race")
    author = team.get("author")
    if fixed or race or author or facts.get("workload") is not None:
        run = key([run, fixed, race, author, facts.get("workload")])
    summary = dict(strategy=strategy, run=run, host=host)
    events = team.get("events", [])
    require(isinstance(events, list), "invalid events")
    active, attempts, reports, workers, failures = {}, {}, {}, set(), {}
    unchecked = {}
    for event in events:
        require(isinstance(event,dict), "invalid worker event")
        name, worker, status = event["id"], event["worker"], event["status"]
        require(event["run"] == run and name in jobs and label(worker), "stale or unknown worker")
        if status == "running":
            require(worker.casefold() not in ("agent","task","explore","general-purpose","reviewer"),
                    "use the actual host handle or tool call ID, not the role")
            require(worker != author, "reviewer must be independent of the author")
            require(name not in active and name not in reports and name not in unchecked and worker not in workers,
                    "duplicate owner or reused worker")
            require(len(active) < cap and attempts.get(name, 0) < 2, "capacity or retry exhausted")
            require(all(dep in reports for dep in jobs[name]["after"]), "dependency not checked")
            workers.add(worker)
            active[name] = worker
            attempts[name] = attempts.get(name, 0) + 1
            continue
        if status in ("progress", "notification"):
            require(active.get(name) == worker, "unknown progress source")
            continue
        require(active.pop(name, None) == worker, "unmatched worker completion: include the earlier running event with same run/id/worker")
        if status in ("failed", "timeout", "cancelled"):
            require(label(event.get("reason")), "missing failure reason")
            failures[name] = event["reason"]
            continue
        require(status == "reported" and label(event.get("evidence")), "missing worker evidence")
        if event.get("revision") != facts["revision"]:
            failures[name] = "wrong revision"
            continue
        if strategy in ("interrogate","hybrid"):
            require(isinstance(event.get("findings"), list), "include all findings or []")
        allowed = jobs[name]["writes"]
        changed = event.get("changed", [])
        require(isinstance(changed, list) and (not allowed or changed), "missing actual write set")
        for path in changed:
            require(label(path) and ".." not in PurePosixPath(path).parts and "\\" not in path
                    and any(path == root or path.startswith(root + "/") for root in allowed),
                    "out-of-scope worker edit")
        if not label(event.get("parent_check")):
            unchecked[name] = event
        else:
            reports[name] = event
    summary.update(complete=list(reports), running=active, retries=failures)
    if unchecked:
        return dict(summary, next="recheck-worker", id=next(iter(unchecked)))
    funds = POLICY["allocation"](team, jobs, strategy, sum(attempts.values()), len(active),
                                 len(reports), strategy == "arena" and len(reports) == len(jobs)
                                 and bool(team.get("scores")))
    summary["budget"] = funds
    if funds["accounted"] >= funds["total"]:
        return dict(summary, next="conserve", cancel=list(active.values()),
                    reason="budget exhausted; preserve results without claiming delivery")
    early = team.get("winner")
    if early:
        require(race == "first-verified" and early["run"] == run and early["id"] in reports
                and label(early.get("verification")), "winner requires a verified result from this race")
        if active:
            return dict(summary, next="cancel", cancel=list(active.values()), reason="verified winner")
        return dict(summary, next="team-complete", selection=early)
    gaps = {n:failures[n] for n in failures if attempts[n] == 2 and n not in reports and n not in active}
    if gaps:
        return dict(summary, next="blocked", gaps=gaps, cancel=list(active.values()))
    if not funds["fits"] and (len(reports) < len(jobs) or (strategy == "arena" and not team.get("scores"))):
        return dict(summary, next="conserve", cancel=list(active.values()),
                    remaining=[name for name in jobs if name not in reports],
                    reason="protect parent verification and delivery reserve")
    ready = [name for name, job in jobs.items() if name not in active and name not in reports
             and all(dep in reports for dep in job["after"])]
    orders = []
    for name in ready[:cap-len(active)]:
        job = jobs[name]
        inputs = {}
        for dep in job["after"]:
            evidence = reports[dep]["evidence"]
            if len(evidence.encode()) > 512:
                evidence = reports[dep].get("reference")
                require(label(evidence), "provide a short dependency reference")
            inputs[dep] = evidence
        order = dict(id=name, run=run, attempt=attempts.get(name, 0)+1, metrics_off=True,
                     revision=facts["revision"], objective=team["objective"], task=job["task"],
                     check=team["check"], writes=job["writes"],
                     isolation="private-copy" if job["writes"] else "read-only",
                     inputs=inputs, allowance=dict(unit=funds["unit"], limit=funds["worker"]))
        require(len(json.dumps(order,ensure_ascii=False).encode()) <= 4096,
                "brief exceeds 4096 bytes; reference the artifact instead")
        orders.append(order)
    if len(reports) < len(jobs):
        return dict(summary, next="dispatch" if orders else "wait-workers", orders=orders,
                    event_order="append running with actual host handle before reported, failed or timeout")
    if strategy == "arena":
        return dict(summary, **arena(team, reports, run, workers))
    if strategy in ("interrogate","hybrid"):
        findings = []
        for name, report in reports.items():
            for f in report["findings"]:
                findings.append(dict(f, id=name + "/" + f["id"]))
        summary["findings"] = findings
    if strategy == "swarm" and any(job["writes"] for job in jobs.values()):
        return dict(summary, next="integrate", owners={n:j["writes"] for n,j in jobs.items()})
    return dict(summary, next="team-complete")
