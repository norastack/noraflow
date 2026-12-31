"""Local NoraFlow measurements. No transcript content, repo writes or network calls."""
import argparse
from collections import defaultdict
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import runpy
import sqlite3
import statistics
import sys
import time

HOME = Path(__file__).resolve().parent
USAGE = runpy.run_path(str(HOME / "usage.py"))
AGENTS = runpy.run_path(str(HOME / "agents_usage.py"))
STATE = Path(os.getenv("NORAFLOW_METRICS_DIR") or
             Path(os.getenv("XDG_STATE_HOME") or Path.home()/".local/state")/"noraflow/metrics")
DB = STATE/"local.sqlite3"
FLAG = STATE/"enabled"
DAY = 86400
RETENTION = 90
PASS = {"done", "request-permission", "push", "open_pr", "check-pr", "merge"}
SKIP = {"metrics", "eval", "reflect", "correct", "no-prose", "retrospective"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, project TEXT, client TEXT, book TEXT, risk TEXT, mode TEXT,
    policy TEXT, started INTEGER, updated INTEGER, step TEXT, decisions INTEGER DEFAULT 0,
    repairs INTEGER DEFAULT 0, fixing INTEGER DEFAULT 0, first_pass INTEGER, last_pass INTEGER,
    ready INTEGER DEFAULT 0, merged INTEGER DEFAULT 0, rolled_back INTEGER,
    missing INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS turns (
    turn TEXT PRIMARY KEY, task TEXT REFERENCES tasks(id) ON UPDATE CASCADE ON DELETE CASCADE,
    session TEXT, offset INTEGER, complete INTEGER, input INTEGER, output INTEGER, cached INTEGER,
    peak INTEGER, peak_pct REAL, calls INTEGER
);
CREATE TABLE IF NOT EXISTS agent_usage (
    turn TEXT REFERENCES turns(turn) ON DELETE CASCADE, agent TEXT, source TEXT,
    complete INTEGER, input INTEGER, output INTEGER, cached INTEGER, peak INTEGER, calls INTEGER,
    PRIMARY KEY(turn,agent)
);
CREATE INDEX IF NOT EXISTS turn_session ON turns(session);
CREATE INDEX IF NOT EXISTS turn_task ON turns(task);
"""


def fingerprint(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:24]


def version():
    h = hashlib.sha256()
    for p in sorted(HOME.parent.glob("noraflow*/**/*")):
        if p.is_file() and p.suffix in (".py", ".md") and not p.is_symlink():
            h.update(str(p.relative_to(HOME.parent)).encode()+b"\0"+p.read_bytes()+b"\0")
    return h.hexdigest()[:12]


def enabled():
    return (not os.getenv("CI") and os.getenv("NORAFLOW_METRICS", "").lower() not in ("off","0","false")
            and not FLAG.is_symlink() and FLAG.is_file() and FLAG.read_text().strip() == fingerprint(str(HOME)))


def private_dir():
    if not STATE.is_absolute() or STATE.is_symlink():
        raise ValueError("choose an absolute private metrics directory")
    STATE.mkdir(parents=True, mode=0o700, exist_ok=True)
    if STATE.stat().st_uid != os.getuid() or STATE.stat().st_mode & 0o077:
        raise ValueError("metrics directory must be private (0700)")
    if any(p.is_symlink() for p in (FLAG,DB)):
        raise ValueError("refusing linked metrics files")


@contextmanager
def database():
    private_dir()
    if not DB.exists():
        DB.touch(mode=0o600, exist_ok=True)
    if DB.stat().st_mode & 0o077:
        raise ValueError("metrics database must be private")
    with closing(sqlite3.connect(DB, timeout=1)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA secure_delete=ON")
        db.executescript(SCHEMA)
        with db:
            db.execute("BEGIN IMMEDIATE")
            # NULL marks turns collected before subagent accounting existed.
            for table, column in (("turns","child_status"), ("tasks","change_key")):
                if column not in {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
            db.execute("DELETE FROM tasks WHERE updated < ?", (int(time.time())-RETENTION*DAY,))
            yield db


def store_turn(db, task, session, sample):
    existing = db.execute("SELECT task FROM turns WHERE turn=?", (sample["turn"],)).fetchone()
    if existing and existing["task"] != task:
        # A host turn cannot be apportioned reliably between two tasks.
        db.execute("UPDATE tasks SET missing=1 WHERE id IN (?,?)", (existing["task"],task))
        return
    try:
        agents = AGENTS["collect"](session, sample)
        status = "complete"
        if any(not a["complete"] for a in agents.values()):
            status = "pending"
        elif any(a["input"] is None for a in agents.values()):
            status = "partial"
    except (ValueError, TypeError, AttributeError, OSError, KeyError):
        agents, status = {}, "partial"
    finished = sample["complete"] and status == "complete"
    # Replace this turn's snapshot, not an increment. The foreign key clears its old children.
    db.execute("""INSERT OR REPLACE INTO turns
                (turn,task,session,offset,complete,input,output,cached,peak,peak_pct,calls,child_status)
                VALUES (:turn,:task,:session,:offset,:complete,:input,:output,:cached,:peak,:peak_pct,:calls,:status)""",
               dict(sample, task=task, offset=sample.get("offset",0), status=status,
                    session=None if finished else session))
    for worker, counts in agents.items():
        db.execute("""INSERT INTO agent_usage VALUES
                     (:turn,:agent,:source,:complete,:input,:output,:cached,:peak,:calls)""",
                   dict(counts, turn=sample["turn"], agent=fingerprint(session,worker)))


def refresh(db, client, session):
    pending = {row["turn"]:row for row in db.execute(
        "SELECT turn,task,offset FROM turns WHERE session=?", (session,))}
    start = min((row["offset"] for row in pending.values()), default=0)
    latest = None
    try:
        for sample in USAGE["turns"](client, session, start):
            if sample.get("worker"):
                return sample
            if sample["turn"] in pending:
                store_turn(db, pending[sample["turn"]]["task"], session, sample)
            latest = sample
    except (AttributeError, TypeError, ValueError, OSError):
        return None
    return latest


def outcome(facts, result):
    """Distinguish actual QA failures from blocked plans and absent evidence."""
    step = result["next"]
    if result["goal"] not in ("verified", "pr", "merged"):
        return None
    if step in PASS and facts.get("review_passed") is True:
        return 1
    if step in ("debug","reassess") and facts.get("repair_needed") is True:
        return 0
    if result.get("review", {}).get("blockers"):
        return 0
    ledger = facts.get("verification") or {}
    revision = result.get("revision")
    if step == "verify" and revision and ledger.get("revision") == revision:
        if any(r.get("status") in ("fail","failed") and r.get("revision") == revision
               for r in ledger.get("rows", []) if isinstance(r,dict)):
            return 0
    return None


def record(db, client, session, facts, result, now, sample):
    book = result.get("source_playbook") or result["playbook"]
    if not book.isascii() or not book.replace("-","").isalpha() or not (HOME/"playbooks"/(book+".md")).is_file():
        return None
    step = result["next"]
    project = fingerprint(facts.get("project") or "unassigned")
    change = facts.get("change_id")
    revision = (facts.get("draft") or {}).get("version")
    if not change and not sample:
        return None
    task = fingerprint(client, project, change, revision) if change else fingerprint(client, sample["turn"], book)
    risk = facts.get("tier", facts.get("risk_level"))
    risk = risk if risk in ("L1","L2","L3") else "unknown"
    mode = result["execution_mode"]
    # Promote the provisional identity once a change or version has been confirmed.
    if change and not db.execute("SELECT 1 FROM tasks WHERE id=?", (task,)).fetchone():
        provisional = []
        if revision:
            provisional.append(fingerprint(client, project, change, None))
        if sample:
            provisional.append(fingerprint(client, sample["turn"], book))
        for prior in provisional:
            changed = db.execute("""UPDATE tasks SET id=?, project=? WHERE id=? AND book=?
                                    AND first_pass IS NULL AND project IN (?,?)""",
                                 (task,project,prior,book,project,fingerprint("unassigned")))
            if changed.rowcount:
                break
    db.execute("""INSERT OR IGNORE INTO tasks(id,project,client,book,risk,mode,policy,started,updated)
                  VALUES(?,?,?,?,?,?,?,?,?)""", (task,project,client,book,risk,mode,version(),now,now))
    row = db.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone()
    if change:
        db.execute("UPDATE tasks SET change_key=? WHERE id=?", (fingerprint(project,change),task))
    passed = outcome(facts, result)
    repairing = step == "debug" and facts.get("repair_needed") is True
    fixing = row["fixing"]
    new_round = int(repairing and not fixing)
    if repairing:
        fixing = 1
    elif step == "verify" or passed == 1:
        fixing = 0
    prompt = step in {"ask","align","approve-design","approve-scope","request-permission"}
    ready = row["ready"]
    if passed is not None:
        ready = passed
    elif step in ("build","mechanical","verify","reproduce","measure","review-evidence","debug") or (
            step in ("blocked","align","reassess") and result["goal"] in ("verified","pr","merged")):
        ready = 0
    rollback = facts.get("rolled_back")
    db.execute("""UPDATE tasks SET updated=?, step=?, decisions=decisions+?,
               repairs=repairs+?, fixing=?, first_pass=coalesce(first_pass,?),
               last_pass=coalesce(?,last_pass), ready=?, merged=max(merged,?),
               rolled_back=coalesce(?,rolled_back), missing=max(missing,?),
               risk=CASE WHEN ?='unknown' THEN risk ELSE ? END WHERE id=?""",
               (now, step, int(prompt and row["step"] != step), new_round, fixing,
                passed, passed, ready, int(passed == 1 and facts.get("merged") is True),
                int(rollback) if type(rollback) is bool else None, int(sample is None), risk,risk,task))
    if sample:
        store_turn(db, task, session, sample)
    return task


def capture(facts, result):
    if not enabled() or result.get("playbook") in SKIP or not result.get("playbook"):
        return
    pair = USAGE["identity"]()
    if not pair or os.getenv("CLAUDE_CODE_AGENT_ID") or facts.get("metrics_off") is True or facts.get("dry_run") is True or facts.get("mode") == "explain":
        return
    client, session = pair
    with database() as db:
        sample = refresh(db, client, session)
        if sample and sample.get("worker"):
            return
        # Settle an earlier final response without installing a global Stop hook.
        prior = db.execute("""SELECT client,session FROM turns JOIN tasks ON tasks.id=task
                              WHERE session IS NOT NULL AND session!=? AND updated>=?
                              ORDER BY updated DESC LIMIT 1""",(session, int(time.time())-DAY)).fetchone()
        if prior:
            refresh(db, prior["client"], prior["session"])
        task = record(db, client, session, facts, result, int(time.time()), sample)
        if task and result["next"] == "done":
            row = db.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone()
            now = int(time.time())
            history = read_rows(db, now-28*DAY, row["project"], client)
            cohort = [x for x in history if all(x[k] == row[k] for k in ("book","risk","mode"))]
            suggestions = analyze(cohort, 14, now)["p4"]
            if row["repairs"] >= 2 or row["first_pass"] == 0 or suggestions:
                result["metrics_hint"] = dict(repairs=row["repairs"], follow_up="reflect",
                                              scope="local-observation", p4=suggestions)


def ratio(rows, predicate):
    return round(100 * sum(bool(predicate(r)) for r in rows) / len(rows), 2) if rows else None


def totals(items, available):
    """An unknown component must not be presented as a zero-cost task."""
    def combine(field, operation=sum):
        values = [item[field] for item in items]
        if not available or None in values:
            return None
        return operation(values) if values else 0

    consumed = combine("inputs")
    generated = combine("outputs")
    return dict(input_tokens=consumed, output_tokens=generated,
                total_tokens=consumed+generated if consumed is not None and generated is not None else None,
                cached_input_tokens=combine("cache"), model_calls=combine("calls"),
                peak_input=combine("peak", max))


def breakdown(rows, details=False):
    main = [r for r in rows if r["turns"] and not r["missing"] and r["turns"] == r["measured"]]
    child = [a for r in rows if not r["missing"] for a in r["children"]]
    legacy = sum(r["legacy"] for r in rows)
    pending = sum(r["pending"] + r["children_pending"] for r in rows)
    main_ok = bool(rows) and len(main) == len(rows)
    child_ok = bool(rows) and not legacy and all(r["turns"] and not r["missing"] and not r["partial"] for r in rows)
    children = totals(child, child_ok)
    combined = totals(main+child, main_ok and child_ok)
    status = ("empty" if not rows else "pending" if pending else
              "partial" if combined["total_tokens"] is None else "complete")
    by_agent = defaultdict(list)
    for item in child:
        by_agent[item["agent"]].append(item)
    result = dict(status=status, main=totals(main,main_ok), children=children, total=combined,
                  agents=len(by_agent), legacy_turns=legacy,
                  pending_child_turns=sum(r["children_pending"] for r in rows),
                  observed_tokens=sum(a["inputs"]+a["outputs"] for a in main+child
                                      if a["inputs"] is not None and a["outputs"] is not None))
    if details:
        result["workers"] = [dict(agent=k[:12], sources=sorted({a["source"] for a in values}),
                                   complete=all(a["complete"] for a in values), **totals(values,True))
                             for k,values in sorted(by_agent.items())]
    return result


def summary(rows):
    checked = [r for r in rows if r["first_pass"] is not None]
    turns = [r for r in rows if r["turns"] and not r["missing"]]
    metered = [r for r in turns if r["measured"] == r["turns"]]
    cached = [r for r in metered if r["cache_rows"] == r["turns"]]
    known = [r for r in rows if r["rolled_back"] is not None]
    def median(group, field):
        return statistics.median(r[field] for r in group) if group else None
    settled = [r for r in rows if r["task_input"] is not None]
    return dict(usage=breakdown(rows), measured_total_tasks=len(settled),
                median_task_input=median(settled,"task_input"),
                tasks=len(rows), measured_tasks=len(metered), interaction_tasks=len(turns),
                unmatched_tasks=sum(r["missing"] for r in rows),
                pending_turns=sum(r["pending"] for r in rows),
                model_calls=sum(r["calls"] for r in metered) if metered else None,
                input_tokens=sum(r["inputs"] for r in metered) if metered else None,
                cached_input_tokens=sum(r["cache"] for r in cached) if cached else None,
                cache_tasks=len(cached),
                output_tokens=sum(r["outputs"] for r in metered) if metered else None,
                median_input=median(metered,"inputs"), median_peak=median(metered,"peak"),
                max_input=max((r["peak"] for r in metered), default=None),
                max_context_pct=max((r["pct"] for r in metered if r["pct"] is not None), default=None),
                median_interactions=median(turns,"turns"), interactions=sum(r["turns"] for r in turns) if turns else None,
                decision_stops=sum(r["decisions"] for r in rows), checked_tasks=len(checked),
                rework_rounds=sum(r["repairs"] for r in checked),
                reworked_tasks=sum(r["repairs"] > 0 for r in checked),
                first_pass_tasks=sum(r["first_pass"] for r in checked),
                rework_pct=ratio(checked,lambda r:r["repairs"]),
                first_pass_pct=ratio(checked,lambda r:r["first_pass"]),
                verified_pct=ratio(checked,lambda r:r["ready"]),
                verified_tasks=sum(r["ready"] for r in checked),
                merged_tasks=sum(r["merged"] for r in checked),
                rollback_known=len(known), rollback_pct=ratio(known,lambda r:r["rolled_back"]))


def read_rows(db, start, project=None, host=None):
    rows = [dict(row) for row in db.execute("""SELECT t.*,count(u.turn) turns,count(u.input) measured,
              count(case when u.turn IS NOT NULL AND u.child_status IS NULL then 1 end) legacy,
              count(case when u.child_status='pending' then 1 end) children_pending,
              count(case when u.child_status='partial' then 1 end) partial,
              count(u.cached) cache_rows, sum(u.calls) calls, sum(u.input) inputs, sum(u.cached) cache, sum(u.output) outputs,
              max(u.peak) peak, max(u.peak_pct) pct, count(case when u.complete=0 then 1 end) pending
              FROM tasks t LEFT JOIN turns u ON t.id=u.task
              WHERE updated>=? AND (? IS NULL OR project=?) AND (? IS NULL OR client=?)
              GROUP BY t.id""", (start,project,project,host,host))]
    # Aggregate independently: joining one main turn to N children would multiply it N times.
    children = defaultdict(list)
    for item in db.execute("""SELECT u.task,a.agent,a.source,a.complete,a.input inputs,
                           a.output outputs,a.cached cache,a.calls,a.peak FROM agent_usage a
                           JOIN turns u ON u.turn=a.turn JOIN tasks t ON t.id=u.task
                           WHERE t.updated>=? AND (? IS NULL OR t.project=?) AND (? IS NULL OR t.client=?)""",
                           (start,project,project,host,host)):
        children[item["task"]].append(item)
    for row in rows:
        row["children"] = children[row["id"]]
        if row["cache_rows"] != row["turns"]:
            row["cache"] = None
        usage = breakdown([row])
        row["task_input"] = usage["total"]["input_tokens"] if usage["status"] == "complete" else None
    return rows


# metric, coverage denominator, direction of degradation, actionable investigation
WATCH = (
    ("median_task_input", "measured_total_tasks", 1, "检查主子合计开销、任务重复分派与上下文传递"),
    ("median_input", "measured_tasks", 1, "检查重复加载的指南和大段工具输出，先用 No Prose 清点"),
    ("median_interactions", "interaction_tasks", 1, "复查重复澄清与交接，保留风险审批"),
    ("rework_pct", "checked_tasks", 1, "用 Correct 核对真实根因与独立事件，再设计失败回放"),
    ("first_pass_pct", "checked_tasks", -1, "提前运行能复现验收失败的检查"),
    ("verified_pct", "checked_tasks", -1, "核对未解决的失败、过期证据和中断任务"),
)


def analyze(rows, days, now):
    cutoff = now-days*DAY
    groups = defaultdict(lambda:[[],[]])
    for row in rows:
        if now-2*days*DAY <= row["updated"] <= now:
            group = tuple(row[k] for k in ("project","client","book","risk","mode"))
            groups[group][int(row["updated"] >= cutoff)].append(row)
    comparisons, findings = [], []
    for keys, (past, recent) in sorted(groups.items()):
        if not recent:
            continue
        project, client, book, risk, mode = keys
        a, b = summary(past), summary(recent)
        label = "/".join((project[:8],client,book,risk,mode))
        signals = []
        for field, count, direction, suggestion in WATCH:
            if project == fingerprint("unassigned") or min(a[count],b[count]) < 5:
                continue
            if field == "median_task_input" and not any(r["children"] for r in past+recent):
                continue
            if count == "measured_tasks":
                settled = [summary([r for r in window if not r["pending"]]) for window in (past,recent)]
                if any(x[count] < 5 for x in settled):
                    continue
                old, new = (x[field] for x in settled)
            else:
                old, new = a[field], b[field]
            threshold = 10 if field.endswith("_pct") else max(1, old*0.2)
            if direction*(new-old) < threshold:
                continue
            signals.append(field)
            findings.append(dict(problem=f"{field} {old} → {new}", proposal=f"{label} {suggestion}",
                                 skill="noraflow", source=f"metrics/{label}/{days}d/{cutoff//DAY}",
                                 scope=label, durable=True, behavior_change=suggestion, used=True,
                                 enforceable=False))
        comparisons.append(dict(cohort=label, previous=a, current=b,
                                previous_policies=sorted({r["policy"] for r in past}),
                                current_policies=sorted({r["policy"] for r in recent}),
                                signals=signals))
    suggestions = []
    if findings:
        reflect = runpy.run_path(str(HOME/"learning.py"))["reflect"]
        for item in reflect({"findings":findings})["accepted"]:
            suggestions.append(dict(source=item["source"], observation=item["problem"],
                hypothesis=item["proposal"], next="eval",
                controls=["同任务同模型配对", "无关任务负对照", "保留所有验收、权限和质量检查"]))
    recent_rows = [r for r in rows if cutoff <= r["updated"] <= now]
    return dict(days=days, as_of=now, sample_minimum=5, summary=summary(recent_rows),
                cohorts=comparisons, p4=suggestions, decision="investigate" if suggestions else "observe")


def report(days=14, project=None, client=None, change_id=None, details=False):
    if change_id and not project:
        raise ValueError("change_id requires project")
    if type(days) is not int or not 1 <= days <= RETENTION//2:
        raise ValueError("choose 1..45 days per window")
    if client not in (None,"claude","codex"):
        raise ValueError("unknown client")
    now = int(time.time())
    active = enabled()
    rows = []
    if DB.exists() and not os.getenv("CI"):
        with database() as db:
            if active:
                for item in db.execute("""SELECT DISTINCT client,session FROM turns JOIN tasks ON tasks.id=task
                                       WHERE session IS NOT NULL AND updated>=?""",(now-2*days*DAY,)).fetchall():
                    refresh(db, item["client"], item["session"])
            rows = read_rows(db, now-2*days*DAY, fingerprint(project) if project else None, client)
    if change_id:
        rows = [r for r in rows if r["change_key"] == fingerprint(fingerprint(project), change_id)]
    result = dict(enabled=active, retention_days=RETENTION, **analyze(rows, days, now))
    if change_id or details:
        result["tasks"] = [dict(task=r["id"][:12],client=r["client"],playbook=r["book"],
                                usage=breakdown([r],True)) for r in rows if r["updated"] >= now-days*DAY]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action",choices=("enable","disable","status","report","purge"))
    parser.add_argument("--days",type=int,default=14)
    parser.add_argument("--project")
    parser.add_argument("--change-id")
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--client",choices=("codex","claude"))
    parser.add_argument("--yes",action="store_true",help="confirm deletion of only the local metrics database")
    args = parser.parse_args()
    if args.action == "report":
        return report(args.days,args.project,args.client,args.change_id,args.details)
    if args.action != "status":
        private_dir()
        if args.action == "enable":
            FLAG.write_text(fingerprint(str(HOME))+"\n")
            FLAG.chmod(0o600)
        elif args.action == "disable":
            FLAG.unlink(missing_ok=True)
        else:
            if not args.yes:
                parser.error("purge requires --yes")
            if DB.exists():
                with database() as db:
                    db.execute("DELETE FROM tasks")
    return dict(enabled=enabled(), path=str(DB), retention_days=RETENTION)


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
