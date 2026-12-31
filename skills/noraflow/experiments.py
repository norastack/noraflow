"""Preregister paired trials, prepare blinded packets and score observed behavior."""
from collections import defaultdict
import hashlib
import itertools
import json
import re
import secrets
import statistics


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def validate(plan):
    mode = plan["mode"]
    require(mode in ("compare", "ablate"), "unknown experiment")
    names = ["control", "variant"] if mode == "compare" else ["full", "domain", "minimal"]
    engine = plan["engine"]
    require(engine in ("model", "router"), "unknown runner")
    require(mode != "ablate" or engine == "model", "prose requires actual model outputs")
    require(set(plan["arms"]) == set(names), "missing comparison arm")
    for arm in plan["arms"].values():
        require(text(arm["revision"]), "pin each source")
        if engine == "model":
            require(isinstance(arm["instructions"], str), "include exact instruction text")
    models = plan["models"]
    require(isinstance(models, list) and models and all(map(text, models)) and
            len(models) == len(set(models)), "invalid models")
    require(engine != "router" or models == ["router"], "router replay is not model evidence")
    minimum = 3 if mode == "ablate" else 2 if engine == "model" else 1
    repeats = plan["repeats"]
    require(type(repeats) is int and minimum <= repeats <= 100, "insufficient or excessive repeats")
    for k in ("min_gain", "floor"):
        require(type(plan[k]) in (int, float) and 0 <= plan[k] <= 100, "invalid " + k)
    if mode == "ablate":
        require(plan["min_gain"] == 0, "ablation uses zero probe regression tolerance")
    else:
        require(plan["min_gain"] > 0 or plan.get("rubric"), "positive adoption threshold required")
    require(text(plan["hypothesis"]), "missing hypothesis")
    tasks = plan["tasks"]
    require(isinstance(tasks, dict) and tasks and len(tasks)*len(models)*repeats*len(names) <= 5000,
            "invalid trial count")
    for task in tasks.values():
        require(type(task.get("negative")) is bool and isinstance(task["expect"], dict)
                and task["expect"] and all(map(text, task["expect"])), "define probes and negative flag")
        if engine == "model":
            require(text(task["prompt"]) and not re.search(
                r"\b(eval|judge|experiment|rubric|score|benchmark|candidate|arena)\b|盲测|评分表",
                task["prompt"], re.I), "remove experiment cues from the request")
        else:
            require(isinstance(task["input"], dict), "router facts required")
    require({t["negative"] for t in tasks.values()} == {True, False}, "need target and negative control")
    rubric = plan.get("rubric")
    if rubric is not None:
        require(engine == "model" and isinstance(rubric, list)
                and 3 <= len(rubric) <= 6 and all(map(text, rubric))
                and len(set(rubric)) == len(rubric), "use 3-6 distinct subjective criteria")
    return names


def freeze(plan):
    arms = validate(plan)
    lock = dict(plan=plan, policy="paired-v1", nonce=secrets.token_hex(16))
    return dict(lock, id=digest(lock))


def assignments(lock):
    require(lock["policy"] == "paired-v1" and lock["id"] == digest({k:lock[k] for k in
            ("plan", "policy", "nonce")}), "registration changed")
    plan = lock["plan"]
    cells = itertools.product(validate(plan), sorted(plan["tasks"]), sorted(plan["models"]),
                              range(plan["repeats"]))
    return dict(sorted((digest([lock["id"], *cell])[:24], cell) for cell in cells))


def packets(lock):
    """Private dispatch list. Send only payload to the individual worker."""
    plan = lock["plan"]
    dispatch = []
    for ticket, (arm, task, model, _) in assignments(lock).items():
        case = plan["tasks"][task]
        if plan["engine"] == "router":
            payload = case["input"]
        else:
            payload = dict(instructions=plan["arms"][arm]["instructions"], prompt=case["prompt"])
        dispatch.append(dict(ticket=ticket, model=model, payload=payload))
    return dispatch


def observe(lock, results):
    slots = assignments(lock)
    require(isinstance(results, list), "expected a result list")
    rows, sources = {}, set()
    for row in results:
        ticket = row["ticket"]
        require(ticket in slots and ticket not in rows, "foreign or duplicate trial")
        rows[ticket] = row
    plan = lock["plan"]
    for ticket, (arm, task, model, repeat) in slots.items():
        row = rows.get(ticket, {})
        audit = row.get("audit", {})
        reason = None
        if not row:
            reason = "missing"
        elif row.get("status") != "ok":
            reason = "dropout"
        elif row.get("model") != model or row.get("revision") != plan["arms"][arm]["revision"]:
            reason = "model or revision drift"
        elif not text(audit.get("trace")) or audit["trace"] in sources:
            reason = "missing or reused trace"
        elif audit.get("leaks") != []:
            reason = "contaminated or unaudited"
        elif audit.get("opened") is not True:
            reason = "exposure unconfirmed"
        elif not isinstance(row.get("output"), dict):
            reason = "invalid output"
        if text(audit.get("trace")):
            sources.add(audit["trace"])
        probes = {}
        for path, expected in plan["tasks"][task]["expect"].items():
            actual = row.get("output")
            for segment in path.split("."):
                if not isinstance(actual, dict) or segment not in actual:
                    probes[path] = False
                    break
                actual = actual[segment]
            else:
                probes[path] = reason is None and encode(actual) == encode(expected)
        yield dict(ticket=ticket, arm=arm, task=task, model=model, repeat=repeat, issue=reason,
                   probes=probes, passed=all(probes.values()), trace=audit.get("trace"),
                   bytes=len(encode(row["output"])) if "output" in row else 0)


def blind_pairs(lock, results):
    plan = lock["plan"]
    require(plan.get("rubric"), "no subjective rubric")
    by_ticket = {r["ticket"]:r for r in results}
    cells = defaultdict(dict)
    for row in observe(lock, results):
        if row["issue"] or plan["tasks"][row["task"]]["negative"]:
            continue
        raw = by_ticket[row["ticket"]]
        require(text(raw.get("artifact")), "supply a sanitized artifact")
        artifact = raw["artifact"]
        require(not any(name.casefold() in artifact.casefold() for name in plan["models"])
                and not re.search(r"\b[0-9a-f]{40,64}\b", artifact), "remove identity clues")
        cell = row["task"], row["model"], row["repeat"]
        cells[cell][row["arm"]] = artifact
    base, *alternatives = validate(plan)
    for cell, variants in cells.items():
        for other in alternatives:
            if base not in variants or other not in variants:
                continue
            pair = digest([lock["id"], cell, variants, other])
            for side, order in enumerate(((base, other), (other, base))):
                yield (pair, other), side, dict(ticket=digest([pair, side])[:24], rubric=plan["rubric"],
                                               prompt=plan["tasks"][cell[0]]["prompt"],
                                               A=variants[order[0]], B=variants[order[1]])


def judgments(lock, results, votes):
    if not lock["plan"].get("rubric"):
        require(not votes, "unrequested votes")
        return {}
    base, *alternatives = validate(lock["plan"])
    totals = {name:dict(wins=0, losses=0, ties=0, flips=0, longer_wins=0, missing=0)
              for name in alternatives}
    groups = defaultdict(list)
    labels = set()
    for (pair, other), side, packet in blind_pairs(lock, results):
        result = totals[other]
        ident = packet["ticket"]
        labels.add(ident)
        vote = votes.get(ident)
        if vote is None:
            result["missing"] += 1
            continue
        require(vote in ("A", "B", "tie"), "invalid blind vote")
        groups[pair].append((vote, packet))
        if side and len(groups[pair]) == 2:
            first, original = groups[pair][0]
            if (first, vote) in (("A","B"), ("B","A")):
                result["losses" if first == "A" else "wins"] += 1
                result["longer_wins"] += int(len(original[first]) > len(original[vote]))
            else:
                result["ties"] += 1
                result["flips"] += int(first == vote != "tie")
    require(set(votes) <= labels, "foreign judgment")
    return totals


def grade(lock, results, votes=None):
    rows = list(observe(lock, results))
    plan = lock["plan"]
    names = validate(plan)
    base = names[0]
    scores, groups, issues = {}, defaultdict(dict), []
    for row in rows:
        groups[(row["task"], row["model"], row["repeat"])][row["arm"]] = row
        if row["issue"]:
            issues.append(dict(ticket=row["ticket"], reason=row["issue"]))
    decisions = {}
    for name in names:
        arm = [r for r in rows if r["arm"] == name]
        scores[name] = dict(assigned=len(arm), valid=sum(not r["issue"] for r in arm),
                            passed=sum(r["passed"] for r in arm),
                            instruction_bytes=len(plan["arms"][name].get("instructions","").encode()))
        diffs, regressions, guards = defaultdict(list), [], []
        for (task, model, rep), group in groups.items():
            before, after = group[base]["probes"], group[name]["probes"]
            for field in before:
                if before[field] and not after[field]:
                    regressions.append([task, model, rep, field])
            if plan["tasks"][task]["negative"]:
                if not group[name]["passed"]:
                    guards.append([task, model, rep])
                continue
            diffs[(task,model)].append(100*(sum(after.values())-sum(before.values())) / len(before))
        cells = [dict(task=t, model=m, median=statistics.median(v), low=min(v), high=max(v))
                 for (t,m),v in sorted(diffs.items())]
        valid = scores[name]["valid"]
        scores[name].update(cells=cells, regressions=regressions, negative_failures=guards,
                            mean_median_gain=statistics.mean(cell["median"] for cell in cells),
                            valid_rate=100*scores[name]["passed"]/valid if valid else None,
                            rate=100*scores[name]["passed"]/len(arm))
        decisions[name] = not regressions and not guards and scores[name]["rate"] >= plan["floor"]
    judgment = judgments(lock, results, votes or {})
    chosen = base
    if issues or any(j["missing"] for j in judgment.values()):
        verdict = "inconclusive"
    elif plan["mode"] == "compare":
        variant = scores["variant"]
        gain = variant["mean_median_gain"]
        votes_for = judgment.get("variant")
        if not decisions["variant"]:
            verdict = "reject"
        elif gain < plan["min_gain"] or (votes_for and votes_for["wins"] <= votes_for["losses"]):
            verdict = "inconclusive"
        else:
            verdict, chosen = "promote", "variant"
    else:
        for name in names[1:]:
            if judgment and judgment[name]["losses"] > judgment[name]["wins"]:
                continue
            if decisions[name] and scores[name]["instruction_bytes"] < scores[chosen]["instruction_bytes"]:
                chosen = name
        verdict = "propose-trim" if chosen != base else "retain"
    return dict(id=lock["id"], verdict=verdict, selected=chosen, scores=scores, gaps=issues,
                judgments=judgment, trials=rows, result_digest=digest([lock["id"], results, votes or {}]))
