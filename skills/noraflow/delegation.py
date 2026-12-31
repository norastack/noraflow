"""Choose a collaboration strategy and reserve integration capacity before dispatch."""
from math import ceil


def require(ok, message):
    if not ok:
        raise ValueError(message)


def policy(facts, step, auto, hybrid):
    review = step == "verify" or (step == "read" and facts["playbook"] == "review")
    if hybrid:
        return ("hybrid", "one independent reviewer") if review else ("serial", "parent implements")
    if not auto:
        return "serial", "guided mode"
    work = facts.get("workload")
    team = facts.get("team")
    if work is None and team is not None:
        # Existing callers supply a deliberately partitioned team without an estimate.
        return "manual", "explicit team"
    work = {} if work is None else work
    require(isinstance(work,dict), "invalid workload")
    size = work.get("size", "unknown")
    slices = work.get("independent", 0)
    require(size in ("small","standard","large","unknown"), "invalid workload size")
    require(type(slices) is int and slices >= 0, "invalid independent slice count")
    for key in ("contested","independent_review","shared_writes","deterministic"):
        require(type(work.get(key,False)) is bool, "invalid workload flag")
    risk = facts.get("tier",facts.get("risk_level","L2"))
    sensitive = risk == "L3" or work.get("independent_review")
    estimates = work.get("estimate")
    if estimates is not None:
        require(isinstance(estimates, dict) and all(type(estimates.get(k)) is int and estimates[k] >= 0
                for k in ("serial", "parallel", "coordination")), "use comparable nonnegative estimates")
    if review and sensitive:
        if size == "large" and slices >= 2 and not work.get("deterministic"):
            return "interrogate", "independent risk areas"
        return "hybrid", "independent check"
    if estimates and estimates["parallel"] + estimates["coordination"] >= estimates["serial"]:
        return "serial", "coordination exceeds estimated gain"
    if size == "small" or work.get("deterministic"):
        return "serial", "local checks preferred"
    if work.get("contested") and step in ("plan","spec","read") and not review:
        return "arena", "competing designs"
    if work.get("shared_writes"):
        return "serial", "shared state"
    if size == "large" and slices >= 2 and step != "diagnose":
        return ("interrogate" if review else "swarm"), "independent work"
    return "serial", "no demonstrated gain"


def reviewer(facts, team):
    request = dict(team or {})
    require(request.get("strategy","hybrid") == "hybrid", "hybrid permits one read-only reviewer")
    request["strategy"] = "hybrid"
    request.setdefault("objective", facts.get("review_scope") or "Review the scoped change against its acceptance criteria.")
    request.setdefault("check", "Return findings with evidence or an explicit empty list.")
    request.setdefault("units", [dict(id="reviewer", task="Check the current revision independently. No writes.")])
    return request


def allocation(team, jobs, strategy, started, active, complete, judge_done):
    """Remaining work includes in-flight reservations. Never count a budget as spend authority."""
    spec = team.get("budget", {})
    require(isinstance(spec,dict), "invalid budget")
    unit = spec.get("unit","starts")
    require(unit in ("starts","tokens","seconds","cents"), "invalid budget unit")
    judge = int(strategy == "arena" and not judge_done)
    default = ceil((len(jobs)*2 + int(strategy=="arena")) * 4/3)
    total = spec.get("total", default if unit == "starts" else None)
    require(type(total) is int and total > 0, "invalid total budget")
    reserve = spec.get("reserve", ceil(total/4))
    cost = spec.get("worker", 1 if unit == "starts" else None)
    spent = spec.get("spent",0)
    require(type(reserve) is int and 0 < reserve <= total, "invalid parent reserve")
    require(type(cost) is int and cost > 0 and type(spent) is int and spent >= 0, "invalid worker cost or spend")
    settled = started - active + int(judge_done)
    reported = [e.get("used", cost) for e in team.get("events", [])
                if e["status"] in ("reported","failed","timeout","cancelled")]
    require(all(type(v) is int and v >= 0 for v in reported), "invalid measured worker use")
    charged = max(spent, sum(reported)+(settled-len(reported))*cost)
    available = total - charged - reserve
    required = (len(jobs)-complete+judge)*cost
    return dict(unit=unit, total=total, reserve=reserve, worker=cost, accounted=charged,
                active=active*cost, remaining_for_new=max(0,available-active*cost),
                fits=available >= required, parent_remaining=max(0,total-charged-active*cost))
