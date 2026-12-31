"""Read a JSON handoff on stdin. No disk writes, external calls or inferred consent."""

import hashlib
import re
import json
import math
import sys


L3_IMPACTS = {
    "architecture", "architecture_change", "permissions", "permission", "auth",
    "authentication", "authorization", "db_migration", "database_migration", "migration",
    "breaking_compatibility", "compatibility_break", "breaking_change", "remove_compatibility",
    ".invar", "invar_contract", "direct_dependency", "direct_dependencies",
    "权限", "鉴权", "架构变更", "数据库迁移", "破坏兼容", "直接依赖",
}


def requires_l3(impacts):
    for impact in impacts:
        key = impact.strip().lower().replace("-", "_").replace(" ", "_")
        if key in L3_IMPACTS or key.startswith(".invar/"):
            return True
    return False


def filled(record, *keys):
    return isinstance(record, dict) and all(
        isinstance(record.get(k), str) and record[k].strip() for k in keys
    )


def texts(values):
    return isinstance(values, list) and all(isinstance(s, str) and s.strip() for s in values)


def demo_allowed(demo):
    """A demo is a separate operation. No fallback to the implementation route."""
    if not isinstance(demo, dict) or demo.get("level") not in ("D1", "D2", "D3"):
        return False
    level = demo["level"]
    real = demo.get("real_resources", False)
    if not isinstance(real, bool) or (real and level != "D3"):
        return False
    required = ["authorized", "isolated"]
    if level in ("D2", "D3"):
        required.append("budget_approved")
    if level == "D3":
        required.extend(("scope_approved", "resources_approved", "data_approved"))
    return all(demo.get(key) is True for key in required)


def valid_choices(draft, options):
    selections = draft.get("selections", [])
    params = draft.get("parameters", {})
    if not texts(selections) or len(selections) != len(set(selections)):
        return False
    if any(options.get(key) != "accepted" for key in selections):
        return False
    if not isinstance(params, dict) or not params.keys() <= set(selections):
        return False
    for item in params.values():
        if not filled(item, "unit"):
            return False
        value = item.get("value")
        if type(value) is not int and not (type(value) is float and math.isfinite(value)):
            return False
    return True


def matches(record, data, draft):
    """Bind confirmations and references to the exact observable choices."""
    return (
        isinstance(record, dict)
        and valid_choices(record, data.get("options", {}))
        and all(record.get(k) == data[k] for k in ("project", "change_id"))
        and all(record.get(k) == draft[k] for k in ("version", "scope", "ids"))
        and record.get("selections", []) == draft.get("selections", [])
        and record.get("parameters", {}) == draft.get("parameters", {})
    )


def criteria_agree(data, draft, receipt, prd):
    """Compare explicit same-version criteria, including structured thresholds."""
    records = [data, draft, receipt]
    if isinstance(prd, dict) and prd.get("version") == draft.get("version"):
        records.append(prd)
    copies = set()
    for record in records:
        if "criteria" not in record:
            continue
        criteria = record["criteria"]
        ids = draft.get("ids")
        if not isinstance(criteria, dict) or not texts(ids) or set(ids) != criteria.keys():
            return False
        for item in criteria.values():
            if not ((isinstance(item, str) and item.strip()) or (isinstance(item, dict) and item)):
                return False
        # JSON distinguishes true from 1, unlike equality between Python dicts.
        copies.add(json.dumps(criteria, sort_keys=True))
    return len(copies) <= 1


def sufficient(record):
    depth = record.get("depth")
    kind = record.get("kind")
    if not filled(record, "revision", "tests", "limits"):
        return False
    if record.get("target_revision", record["revision"]) != record["revision"]:
        return False
    if kind in ("local", "offline") and not filled(record, "evidence"):
        return False
    if depth == "R0":
        return kind in ("local", "offline")
    if kind not in ("upstream", "offline") or depth not in ("R1", "R2", "R3"):
        return False
    keys = [
        "source", "entry", "architecture", "dependencies", "history", "license",
        "choice", "counterexample", "verification",
    ]
    if depth in ("R2", "R3"):
        keys.append("comparison")
    if depth == "R3":
        keys.extend(("failure_model", "compatibility", "isolation", "rollback"))
    return filled(record, *keys)


def research_gap(data, draft):
    research = data.get("research", [])
    records = research if isinstance(research, list) else [research]
    required = set(draft["ids"])
    covered = set()
    revisions = {}
    resolved = {}
    for record in records:
        if not filled(record, "version"):
            return "research"
        if record.get("version") != draft["version"]:
            continue  # Preserve past revisions without counting them.
        if any(record.get(k) != data[k] for k in ("project", "change_id")):
            return "research"
        ids = record.get("ids")
        if not ids or not texts(ids) or not set(ids) <= required:
            return "research"
        conflicts = record.get("conflicts", [])
        if (
            record.get("critical_unknowns", []) != []
            or not texts(conflicts)
            or (conflicts and not filled(record, "resolution"))
            or record.get("sufficient", True) is not True
            or (
                record.get("kind") == "offline"
                and (record.get("sufficient") is not True or not filled(record, "reason"))
            )
        ):
            return "blocked"
        if not sufficient(record):
            return "research"
        if filled(record, "source"):
            reviewed = record.get("resolved_revisions", [])
            if not texts(reviewed):
                return "blocked"
            for key in ids:
                pair = (record["source"].strip(), key)
                revisions.setdefault(pair, set()).add(record["revision"])
                if conflicts and reviewed:
                    resolved.setdefault(pair, []).append(set(reviewed))
        covered.update(ids)
    for pair, versions in revisions.items():
        if len(versions) > 1 and versions not in resolved.get(pair, []):
            return "blocked"
    return None if covered == required else "research"


def approval_matches(data, draft, prefix):
    return (
        data.get(prefix + "_version") == draft["version"]
        and data.get(prefix + "_project") == data["project"]
        and data.get(prefix + "_change_id") == data["change_id"]
    )


def delegated(data):
    """A grant comes from the matching acceptance. Modes never confer approval."""
    acceptance = data.get("acceptance")
    grant = acceptance.get("delegation") if isinstance(acceptance, dict) else None
    return (
        data.get("tier", data.get("risk_level")) == "L2"
        and filled(grant, "granted_by")
        and grant.get("scope") == "ordinary-engineering"
        and acceptance.get("authorization") == "implement"
    )


def valid_decision(data, draft):
    decision = data.get("technical_decision")
    return (
        delegated(data)
        and data.get("spec_approved", False) is False and not data.get("design_approval")
        and filled(decision, "digest")
        and decision.get("source") == "delegated"
        and decision.get("validation") == "passed"
        and re.fullmatch(r"sha256:[0-9a-f]{64}", decision["digest"]) is not None
        and decision.get("version") == draft["version"]
        and all(decision.get(k) == data[k] for k in ("project", "change_id"))
    )


def index_digest(entries):
    """Same revision on PR and local index, excluding the self-referencing receipt."""
    h = hashlib.sha256()
    for entry in entries.split(b"\0"):
        if entry:
            meta, name = entry.split(b"\t", 1)
            if not meta.endswith(b" 0"):
                raise ValueError("unmerged Git index")
            if name != b".noraflow/delivery.json":
                h.update(entry + b"\0")
    return "sha256:" + h.hexdigest()


def design_digest(files):
    """Hash relative paths and contents, ignoring only task completion marks."""
    contents = dict(files)
    contents["tasks.md"] = re.sub(r"(?m)^(\s*- )\[[xX]\]", r"\1[ ]", contents["tasks.md"])
    encoded = json.dumps(contents, sort_keys=True).encode()
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def route(data):
    if not isinstance(data, dict):
        return {"next": "blocked", "reason": "invalid handoff"}
    mode = data.get("mode", "work")
    draft, receipt = data.get("draft", {}), data.get("acceptance", {})
    fields = (
        "original", "plain", "terms", "facts", "baseline", "proposed", "inferred",
        "answer", "answers", "questions", "options", "goal", "non_goals", "prompt",
        "criteria", "draft",
    )
    context = {k: data[k] for k in fields if k in data}
    if isinstance(receipt, dict):
        if "answers" in receipt or "answers" in context:
            previous, current = receipt.get("answers", []), context.get("answers", [])
            if not texts(previous) or not texts(current):
                return {"next": "blocked", "reason": "invalid answers"}
            context["answers"] = list(dict.fromkeys(previous + current))
        if "pending" in receipt:
            current, pending = context.get("questions", []), receipt["pending"]
            if not texts(current) or not texts(pending):
                return {"next": "blocked", "reason": "invalid pending questions"}
            context["questions"] = list(dict.fromkeys(current + pending))
    if mode in ("read", "explain") or data.get("read_only") is True:
        return {"next": "read", "context": context}
    if str(data.get("stage", "")).strip().lower() in ("archived", "abandoned"):
        return {"next": "blocked", "reason": "closed change"}
    flags = ("read_only", "plan_only", "prd_only", "changed", "batch_requested")
    if mode not in ("work", "demo") or any(not isinstance(data.get(k, False), bool) for k in flags):
        return {"next": "blocked", "reason": "invalid mode or authorization fields"}
    if not isinstance(draft, dict) or not isinstance(receipt, dict):
        return {"next": "align", "draft": context}
    authorization = receipt.get("authorization", "")
    if authorization not in ("", "prd", "plan", "implement"):
        return {"next": "blocked", "reason": "invalid acceptance authorization"}
    prd_only = data.get("prd_only") or authorization == "prd"
    plan_only = data.get("plan_only") or authorization == "plan"
    if mode == "demo":
        if plan_only or prd_only or not demo_allowed(data.get("demo")):
            return {"next": "read"}
        return {"next": "demo"}

    questions = context.get("questions", [])
    options = data.get("options", {})
    if (
        not texts(questions)
        or not texts(data.get("impacts", []))
        or not isinstance(options, dict)
        or any(v not in ("pending", "accepted", "rejected", "deferred") for v in options.values())
    ):
        return {"next": "blocked", "reason": "invalid clarification fields"}
    tier = data.get("tier", data.get("risk_level", "L2"))
    if tier not in ("L1", "L2", "L3") or data.get("risk_level", tier) != tier:
        return {"next": "blocked", "reason": "missing or conflicting risk tier"}
    if questions:
        return {
            "next": "ask",
            "context": context,
            "ask": questions if data.get("batch_requested") else questions[:1],
        }
    prd = data.get("prd")
    if not criteria_agree(data, draft, receipt, prd):
        return {"next": "align", "draft": context}
    mechanical = data.get("mechanical", {})
    if (
        tier == "L1"
        and not (prd_only or options or data.get("changed") or data.get("impacts"))
        and isinstance(mechanical, dict)
        and all(mechanical.get(k) is True for k in ("unique", "exact", "no_choice", "invariant"))
    ):
        return {"next": "plan" if plan_only else "mechanical"}
    ids = draft.get("ids")
    if (
        data.get("changed")
        or not filled(data, "project", "change_id")
        or not filled(draft, "version", "scope")
        or not ids
        or not texts(ids)
        or len(set(ids)) != len(ids)
        or not valid_choices(draft, options)
        or not matches(receipt, data, draft)
        or not filled(receipt, "confirmed_by")
        or not authorization
    ):
        return {"next": "align", "draft": context}
    if prd_only or not matches(prd, data, draft) or not filled(prd, "ref"):
        return {"next": "prd"}
    if tier != "L3" and requires_l3(data.get("impacts", [])):
        return {"next": "blocked", "reason": "declared impacts require L3 and scope review"}
    gap = research_gap(data, draft)
    if gap:
        return {"next": gap}
    if tier == "L3" and (
        not approval_matches(data, draft, "scope_approval") or not filled(data, "scope_approval")
    ):
        return {
            "next": "approve-scope",
            "reason": "L3 needs current scope approval before design",
            "clear": [
                "scope_approval", "scope_approval_project", "scope_approval_change_id",
                "scope_approval_version", "spec_approved", "approval_project", "approval_change_id",
                "approval_version", "design_approval", "rollback_approval",
            ],
        }
    if plan_only:
        return {"next": "plan"}
    if data.get("technical_decision") is not None:
        if valid_decision(data, draft):
            return {"next": "build"}
        return {"next": "approve-design", "reason": "invalid or conflicting delegation"}
    if tier != "L1" and (
        data.get("spec_approved") is not True
        or not approval_matches(data, draft, "approval")
        or not filled(data, "design_approval")
        or (tier == "L3" and not filled(data, "rollback_approval"))
    ):
        return {"next": "approve-design"}
    return {"next": "build"}


def proof(data):
    required = data.get("required")
    if (
        not isinstance(required, dict)
        or not required
        or not texts(list(required))
        or not texts(data.get("critical"))
        or set(data["critical"]) - required.keys()
        or not isinstance(data.get("rows"), list)
        or not all(filled(row, "id") for row in data["rows"])
        or not filled(data, "revision")
        or ("version" in data and not filled(data, "version"))
        or ("version" not in data and any("version" in row for row in data["rows"]))
    ):
        return {"ready": False, "blocked": {"scope": "invalid requirements"}}
    blocked = {}
    # Legacy packs had no version or origin. A versioned pack needs both.
    default_origin = None if "version" in data else "production"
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
        elif row.get("origin", default_origin) != "production":
            blocked[key] = "not production evidence"
        elif "version" in data and row.get("version") != data["version"]:
            blocked[key] = "wrong acceptance version"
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
    return {"ready": not blocked, "blocked": blocked}


OWNERS = {
    "process": "noraflow",
    "business": "product regression",
    "framework": "shared framework",
    "boundary": "Invar policy",
    "wiring": "PatternPack",
    "manual": "project playbook",
}


# Fixed destinations only. A finding cannot supply an arbitrary repository or path.
CANDIDATE_TARGETS = {
    "framework": {"go": "gobase", "kubernetes": "controlplane", "project": "project/internal"},
    "wiring": {
        "gobase": "gobase/invar", "controlplane": "controlplane/invar",
        "project": "project/invar", "generic": "Invar/packs",
    },
    "boundary": {
        "gobase": "gobase/.invar", "controlplane": "controlplane/.invar",
        "project": "project/.invar", "generic": "Invar",
    },
}


def candidate(data):
    """Route a single finding for discussion or review. Never write to its target."""
    if not filled(data, "source", "hypothesis", "scope", "domain"):
        return {"state": "unattributed"}
    domain = data["domain"]
    targets = CANDIDATE_TARGETS.get(domain)
    if targets is None and (domain not in ("business", "process", "knowledge") or "binding" in data):
        return {"state": "unattributed"}
    owner = "Invar" if domain == "knowledge" else OWNERS[domain]
    result = dict(state="candidate", owner_type=owner, next="propose")
    if targets:
        if "binding" not in data:
            return result  # Ownership class only. No implicit cross-project review.
        if not filled(data, "binding") or data["binding"] not in targets:
            return {"state": "unattributed"}
        result["target"] = targets[data["binding"]]
        if result["target"] == "gobase":
            consumers = data.get("consumers", [])
            if not texts(consumers):
                return {"state": "unattributed"}
            uses = {s.strip().casefold() for s in consumers}
            if len(uses) < 2 and not filled(data, "reuse_evidence"):
                # Approval to review a shared package cannot authorize a different target.
                return dict(result, target="project/internal", reason="insufficient reuse evidence")
    if data.get("authorized") is True and filled(data, "revision", "evidence"):
        result["next"] = "review"
    return result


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
    if not isinstance(events, list) or not events or any(
        not isinstance(event, dict)
        or not isinstance(event.get("severe", False), bool)
        or not isinstance(event.get("missed", False), bool)
        for event in events
    ):
        return {"state": "unattributed"}
    latest = events[-1]
    root = ("rule", "condition", "gap")
    if not filled(latest, *root, "event", "evidence") or latest.get("domain") not in OWNERS:
        return {"state": "unattributed"}
    matching = [event for event in events if all(event.get(k) == latest[k] for k in root)]
    if any(not filled(event, "event", "evidence") for event in matching):
        return {"state": "unattributed"}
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
        and fix.get("method") in ("structure", "types", "framework", "generation", "check", "test", "workflow")
        and (
            (fix.get("method") != "workflow" and latest["domain"] != "manual")
            or filled(fix, "automation_limits")
        )
        and filled(fix.get("replay", {}), *unique)
        and (not missed or filled(fix, "miss_cause"))
        and (not severe or filled(fix, "review", "residual_risk"))
    ):
        state = "closed"
    return dict(result, state=state)


if __name__ == "__main__":
    actions = {"route": route, "proof": proof, "incidents": incidents, "candidate": candidate}
    action = actions[sys.argv[1]]
    result = action(json.load(sys.stdin))
    print(json.dumps(result, ensure_ascii=False))
    if result.get("ready") is False or result.get("state") in (
        "unattributed",
        "open",
        "pending-approval",
    ):
        sys.exit(1)
