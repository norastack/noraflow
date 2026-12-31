"""Evidence checks shared by guided runs, team reviews and the delivery verifier."""
import math
from statistics import median


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def fields(record, *names):
    return isinstance(record, dict) and all(text(record.get(k)) for k in names)


def principles(book, step):
    rules = ["understand-before-acting"]
    if book in ("bug-fix", "incident") or step in ("diagnose", "test-premise", "debug"):
        rules += ["attack-the-premise", "verify-real-surface"]
    if book == "performance":
        rules += ["explain-the-number", "verify-real-surface"]
    if book in ("architecture", "prototype") or step in ("spec", "plan", "approve-design"):
        rules += ["data-shape-first", "compare-alternatives", "prototype-uncertainty"]
    if step in ("build", "mechanical", "debug"):
        rules += ["smallest-sufficient-change", "data-shape-first"]
    if book in ("verification", "review", "shipping") or step in ("verify", "done", "review-evidence"):
        rules += ["verify-before-accepting", "prove-it-works", "verify-real-surface"]
    if book == "retrospective" or step in ("done", "reassess"):
        rules.append("encode-lessons")
    return list(dict.fromkeys(rules))


def diagnosis(data, tier):
    failures = data.get("failures", [])
    require(isinstance(failures, list) and all(fields(f, "premise", "gate", "observed")
                                              for f in failures), "invalid failed attempts")
    if len(failures) >= 3:
        return dict(next="blocked", reason="three failed attempts; stop editing and reassess")
    if len(failures) == 2:
        a, b = failures
        if (a["premise"], a["gate"]) == (b["premise"], b["gate"]):
            probe = data.get("probe", {})
            if not (fields(probe, "command", "prediction", "observed")
                    and probe.get("premise") == a["premise"] and probe.get("gate") == a["gate"]
                    and type(probe.get("supported")) is bool):
                return dict(next="test-premise", premise=a["premise"], gate=a["gate"])
            if not probe["supported"] and (not text(data.get("revised_hypothesis"))
                                           or data["revised_hypothesis"] == a["premise"]):
                return dict(next="reassess", reason="premise disproved")
        if tier == "L1":
            return dict(next="reassess", reason="two L1 failures require risk reassessment")
    if not fields(data, "surface", "command", "failure", "cause", "evidence"):
        return dict(next="diagnose", access="read")
    return None


def regression(data, revision):
    after = data.get("after", {})
    return (fields(after, "surface", "command", "actual", "revision")
            and after["surface"] == data["surface"] and after["command"] == data["command"]
            and after["revision"] == revision and after.get("passed") is True
            and after["actual"] != data["failure"])


def samples(run):
    require(fields(run, "revision", "method", "workload", "environment", "proof"),
            "missing benchmark context")
    values = run.get("samples")
    require(isinstance(values, list) and len(values) >= 3 and all(
        type(x) in (int, float) and math.isfinite(x) and x >= 0 for x in values),
        "need at least three finite nonnegative measurements")
    require(run.get("correct") is True, "workload correctness not demonstrated")
    return median(values)


def benchmark(data, revision):
    require(fields(data, "metric", "unit", "bottleneck"), "identify the metric, unit and limiter")
    direction = data.get("direction")
    require(direction in ("min", "max"), "invalid metric direction")
    budget, attempt = data.get("budget", 1), data.get("attempt", 1)
    require(type(budget) is int and type(attempt) is int and 1 <= attempt <= budget,
            "invalid or exhausted performance budget")
    baseline = data["baseline"]
    before = samples(baseline)
    candidate = data["candidate"]
    after = samples(candidate)
    require(candidate["revision"] == revision and baseline["revision"] != revision,
            "missing or stale benchmark revision")
    require(all(baseline[k] == candidate[k] for k in ("method", "workload", "environment")),
            "incomparable benchmarks")
    sign = 1 if direction == "max" else -1
    delta = (after - before) * sign
    floor = data.get("noise")
    require(type(floor) in (int, float) and math.isfinite(floor) and floor >= 0,
            "provide measured noise in the same units")
    goal = data.get("target")
    require(goal is None or (type(goal) in (int, float) and math.isfinite(goal)), "invalid target")
    reached = goal is None or sign * (after - goal) >= 0
    return dict(before=before, after=after, gain=delta, improved=delta > floor,
                remaining=budget-attempt, disposition="keep" if delta > floor else "revert",
                accepted=delta > floor and reached, metric=data["metric"], unit=data["unit"])


def review(report, revision):
    """Classify each observation before grouping. Never execute worker-provided commands."""
    require(text(revision) and report.get("revision") == revision, "review revision mismatch")
    findings, checks = report["findings"], report.get("checks", {})
    require(isinstance(findings, list) and isinstance(checks, dict), "invalid review")
    seen, kept, pending, dropped = set(), {}, [], []
    for finding in findings:
        require(fields(finding, "id", "root", "location", "expected", "actual", "severity"),
                "invalid review finding")
        key = finding["id"]
        require(key not in seen, "duplicate finding")
        seen.add(key)
        severity = finding["severity"]
        require(severity in ("critical", "major", "minor"), "invalid severity")
        check = checks.get(key)
        if check is None:
            pending.append(key)
            continue
        require(fields(check, "proof", "reason") and check.get("revision") == revision,
                "invalid parent check")
        if check.get("verdict") == "drop":
            dropped.append(dict(id=key, reason=check["reason"]))
            continue
        require(check.get("verdict") == "keep", "invalid verdict")
        require(check.get("observed") == finding["actual"] != finding["expected"],
                "finding not confirmed")
        if finding.get("kind") == "runtime":
            require(fields(finding, "command") and check.get("command") == finding["command"],
                    "rerun the original repro")
        else:
            require(finding.get("kind") == "static" and fields(finding, "rule")
                    and check.get("rule") == finding["rule"], "missing invariant check")
        kept.setdefault(finding["root"], []).append(key)
    require(set(checks) <= seen, "orphan review check")
    accepted = {key for ids in kept.values() for key in ids}
    blockers = [f["id"] for f in findings if f["id"] in accepted and f["severity"] != "minor"]
    return dict(confirmed=kept, pending=pending, dropped=dropped, blockers=blockers,
                passed=not blockers and not pending)
