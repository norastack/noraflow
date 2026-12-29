"""Read a JSON handoff on stdin. No disk writes, external calls or inferred consent."""

import json
import sys


def filled(record, *keys):
    return all(isinstance(record.get(k), str) and record[k].strip() for k in keys)


def route(data):
    if data.get("mode") == "read":
        return {"next": "read"}
    draft, receipt = data.get("draft") or {}, data.get("acceptance") or {}
    if not isinstance(draft, dict) or not isinstance(receipt, dict):
        return {"next": "align"}
    questions = data.get("questions", [])
    if (
        not isinstance(questions, list)
        or not all(isinstance(q, str) and q.strip() for q in questions)
        or any(
            not isinstance(data.get(k, False), bool)
            for k in ("plan_only", "changed", "batch_requested")
        )
    ):
        return {"next": "blocked", "reason": "invalid clarification or authorization fields"}
    plan_only = data.get("plan_only") is True or receipt.get("authorization") == "plan"
    tier = data.get("tier", data.get("risk_level", "L2"))
    if tier not in ("L1", "L2", "L3") or data.get("risk_level", tier) != tier:
        return {"next": "blocked", "reason": "missing or conflicting risk tier"}
    mechanical = data.get("mechanical", {})
    if (
        not data.get("changed")
        and tier == "L1"
        and not questions
        and isinstance(mechanical, dict)
        and all(mechanical.get(k) is True for k in ("unique", "exact", "no_choice", "invariant"))
    ):
        return {"next": "plan" if plan_only else "mechanical"}
    if questions:
        return {
            "next": "ask",
            "context": {
                k: data[k]
                for k in ("original", "plain", "terms", "facts", "baseline", "proposed")
                if k in data
            },
            "ask": questions if data.get("batch_requested") is True else questions[:1],
        }
    ids = draft.get("ids")
    if (
        data.get("changed")
        or not filled(draft, "version", "scope")
        or not isinstance(ids, list)
        or not ids
        or not all(isinstance(i, str) and i.strip() for i in ids)
        or len(set(ids)) != len(ids)
        or (data.get("change_id") and receipt.get("change_id") != data["change_id"])
        or any(receipt.get(k) != draft[k] for k in ("version", "scope", "ids"))
        or not filled(receipt, "confirmed_by")
        or receipt.get("authorization") not in ("plan", "implement")
    ):
        return {
            "next": "align",
            "draft": {
                key: data[key]
                for key in (
                    "original",
                    "plain",
                    "terms",
                    "facts",
                    "answer",
                    "goal",
                    "non_goals",
                    "inferred",
                    "proposed",
                    "baseline",
                    "prompt",
                    "criteria",
                    "draft",
                )
                if key in data
            },
        }
    research = data.get("research", [])
    records = research if isinstance(research, list) else [research]
    covered = set()
    for record in records:
        if not isinstance(record, dict):
            return {"next": "research"}
        if record.get("version") != draft["version"]:
            continue
        kind = record.get("kind")
        if kind == "offline":
            if record.get("sufficient") is not True or not filled(
                record, "reason", "evidence", "limits"
            ):
                return {"next": "blocked"}
        elif not (
            (kind == "local" and filled(record, "evidence"))
            or (
                kind == "upstream"
                and filled(record, "source", "tests", "history", "choice", "counterexample", "limits")
            )
        ):
            return {"next": "research"}
        record_ids = record.get("ids", [])
        if not isinstance(record_ids, list) or not all(isinstance(i, str) for i in record_ids):
            return {"next": "research"}
        covered.update(record_ids)
    if not set(ids).issubset(covered):
        return {"next": "research"}
    if plan_only:
        return {"next": "plan"}
    if tier != "L1" and (
        data.get("spec_approved") is not True
        or data.get("approval_version") != draft["version"]
        or not filled(data, "design_approval")
    ):
        return {"next": "approve-design"}
    if tier == "L3" and not filled(data, "scope_approval", "design_approval", "rollback_approval"):
        return {"next": "approve-design"}
    return {"next": "build"}


def proof(data):
    required = data["required"]
    blocked = {}
    for key, kind in required.items():
        if kind not in ("runtime", "manual", "static"):
            blocked[key] = "unknown evidence type"
            continue
        matches = [r for r in data["rows"] if r["id"] == key]
        if len(matches) != 1:
            blocked[key] = "missing or duplicate evidence"
            continue
        row = matches[0]
        if row.get("status") != "pass":
            blocked[key] = row.get("status", "not-run")
        elif not filled(
            row, "revision", "environment", "input", "expected", "actual", "command", "proof"
        ):
            blocked[key] = "incomplete evidence"
        elif row["revision"] != data["revision"] or row.get("kind") != kind:
            blocked[key] = "wrong revision or evidence type"
        elif kind == "manual" and not filled(row, "confirmed_by"):
            blocked[key] = "human decision missing"
        elif key in data["critical"]:
            c = row.get("control", {})
            if (
                not filled(c, "signal", "observed", "proof")
                or c["signal"] != c["observed"]
                or c.get("failed") is not True
                or c.get("restored") is not True
            ):
                blocked[key] = "invalid negative control"
    for row in data["rows"]:
        if row["id"] not in required and (row.get("status") != "n/a" or not filled(row, "reason")):
            blocked[row["id"]] = "unclassified result"
    if not required or set(data["critical"]) - required.keys():
        blocked["scope"] = "invalid requirements"
    return {"ready": not blocked, "blocked": blocked}


OWNERS = {
    "process": "noraflow",
    "business": "product regression",
    "framework": "shared framework",
    "boundary": "Invar policy",
    "wiring": "PatternPack",
    "manual": "project playbook",
}


def independent_events(events):
    # Event IDs and evidence links can both be aliases. Join all IDs that
    # share a source before counting so late links also collapse earlier rows.
    aliases, first_source = {}, {}
    for event in events:
        key = event["event"].strip()
        first = first_source.setdefault(event["evidence"].strip(), key)
        aliases.setdefault(key, set()).add(first)
        aliases[first].add(key)
    seen = set()
    for key in aliases:
        if key in seen:
            continue
        yield key
        pending = [key]
        while pending:
            current = pending.pop()
            if current not in seen:
                seen.add(current)
                pending.extend(aliases[current] - seen)


def incidents(data):
    events = data.get("events")
    if not events:
        return {"state": "unattributed"}
    latest = events[-1]
    root = ("rule", "condition", "gap")
    if not filled(latest, *root, "event", "evidence") or latest.get("domain") not in OWNERS:
        return {"state": "unattributed"}
    matching = [
        event
        for event in events
        if filled(event, "event", "evidence") and all(event.get(k) == latest[k] for k in root)
    ]
    unique = list(independent_events(matching))
    severe = any(event.get("severe") is True for event in matching)
    missed = any(event.get("missed") is True for event in matching)
    result = dict(count=len(unique), events=sorted(unique), owner_type=OWNERS[latest["domain"]])
    if len(unique) < 2 and not severe and not missed:
        return dict(result, state="regression")
    fix = data.get("fix", {})
    state = "open"
    if fix.get("authorized") is False:
        state = "pending-approval"
    elif (
        fix.get("authorized") is True
        and filled(fix, "owner", "repo", "measure", "negative", "positive")
        and fix.get("method") in ("structure", "framework", "generation", "check", "test", "workflow")
        and filled(fix.get("replay", {}), *unique)
        and (not missed or filled(fix, "miss_cause"))
        and (not severe or filled(fix, "review", "residual_risk"))
    ):
        state = "closed"
    return dict(result, state=state)


if __name__ == "__main__":
    action = {"route": route, "proof": proof, "incidents": incidents}[sys.argv[1]]
    result = action(json.load(sys.stdin))
    print(json.dumps(result, ensure_ascii=False))
    if result.get("ready") is False or result.get("state") in (
        "unattributed",
        "open",
        "pending-approval",
    ):
        sys.exit(1)
