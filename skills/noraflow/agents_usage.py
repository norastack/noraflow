"""Attribute native child requests to one main turn, not to the lifetime of a worker."""
import json
from pathlib import Path
import re
import runpy

U = runpy.run_path(str(Path(__file__).with_name("usage.py")))
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
READ_ERRORS = (OSError, TypeError, ValueError, KeyError, AttributeError)


def codex_worker(path, parent, turn):
    """Require both a matching spawn edge and a matching turn in the child transcript."""
    def child_records():
        valid = False
        for pos, row in U["records"](path, "codex"):
            if row.get("type") == "session_meta":
                source = row["payload"].get("source")
                spawn = source.get("subagent", {}).get("thread_spawn", {}) if isinstance(source,dict) else {}
                valid = spawn.get("parent_thread_id") == parent
            if valid:
                yield pos, row

    selected = False
    complete = False
    samples, links, owned = {}, {}, set()
    for kind, key, value in U["codex_events"](child_records(), child=True):
        if kind == "start":
            worker_turn = key
            selected = False
        elif kind == "parent":
            # Ignore forked history and requests made for other main turns.
            selected = (worker_turn != turn["_id"] and worker_turn not in turn["_parents"]
                        and (value == turn["_id"] if value else key in turn["_parents"]))
            if selected:
                owned.add(worker_turn)
                complete = False
        elif selected and kind == "sample":
            samples[key] = value
        elif selected and kind == "link":
            U["link"](links, kind, key, value)
        elif selected and kind == "end":
            complete = True
    return samples, links, owned, complete


def codex(session, turn):
    current = dict(turn, _parents={turn["_id"]})
    queue = [(session, key, event, current) for key,event in turn["_links"].items()]
    found, traversed = {}, set()
    while queue:
        parent, agent, event, context = queue.pop()
        if agent == session or (parent, agent) in traversed:
            continue
        traversed.add((parent, agent))
        if agent in found and found[agent]["source"] == "log":
            continue
        try:
            path = U["transcript"]("codex", agent)
            if path is None:
                raise ValueError("missing child")
            samples, links, owned, done = codex_worker(path, parent, context)
            if not owned and event not in ("started", "interacted", "resumed"):
                # A late completion notification may belong to a previous turn.
                continue
            if not owned:
                raise ValueError("unconfirmed child turn")
            found[agent] = U["summarize"]({"source":"log"}, samples, done)
            queue.extend((agent, key, state, dict(turn, _parents=owned)) for key,state in links.items())
        except READ_ERRORS:
            if event in ("started", "interacted", "resumed"):
                found[agent] = U["summarize"]({"source":"missing"}, {}, False)
    return found


def sidecar(folder, agent, suffix):
    if not isinstance(agent,str) or not SAFE_ID.fullmatch(agent):
        raise ValueError("invalid worker id")
    path = folder / ("agent-" + agent + suffix)
    if path.resolve() != path:
        raise ValueError("unsafe child path")
    return path


def claude_worker(path, session, agent, prompt, seen):
    samples, links = {}, {}
    eligible, complete = False, False
    prompts = 0

    def matched():
        nonlocal eligible
        fork = False
        for offset, row in U["records"](path, "claude"):
            if row.get("agentId") != agent:
                continue
            if row.get("type") == "fork-context-ref":
                if row.get("parentSessionId") != session:
                    raise ValueError("wrong fork parent")
                fork = True
                continue
            if row.get("sessionId") != session:
                continue
            if fork and row.get("type") == "user" and not row.get("isMeta"):
                # Forks start with the parent's tool result and the worker brief
                # in one user message. Do not count it as a human interaction.
                blocks = row.get("message", {}).get("content")
                if isinstance(blocks, list) and prompt and row.get("promptId") == prompt:
                    kinds = {b.get("type") for b in blocks if isinstance(b, dict)}
                    if {"tool_result", "text"} <= kinds:
                        eligible = True
                fork = False
            yield offset, row
    for kind, key, value in U["claude_events"](matched(), child=True):
        if kind == "prompt":
            prompts += 1
            if not prompt and prompts > 1:
                raise ValueError("no prompt key for a reused worker")
            eligible = key == prompt if prompt else True
            if eligible:
                complete = False
        elif eligible and kind == "sample" and key not in seen:
            samples[key] = value
        elif eligible and kind in ("link","receipt"):
            U["link"](links,kind,key,value)
        elif eligible and kind == "end":
            complete = True
    seen.update(samples)
    return samples, links, complete


def claude(session, turn):
    path = U["transcript"]("claude",session)
    folder = path.with_suffix("")/"subagents"
    seen = set(turn.get("_seen", ()))
    queue = list(turn["_links"].items())
    found, visited, metadata = {}, set(), {}
    if folder.resolve() == folder:
        for meta in folder.glob("agent-*.meta.json"):
            if meta.is_symlink() or not meta.is_file():
                continue
            try:
                record = json.loads(meta.read_text())
                call = record.get("toolUseId")
                if isinstance(call,str):
                    metadata[call] = meta.name[6:-10]
            except READ_ERRORS:
                continue
    while queue:
        call, receipt = queue.pop()
        if call in visited:
            continue
        visited.add(call)
        receipt = receipt or {}
        agent = receipt.get("agentId") or metadata.get(call)
        if not agent:
            found["pending:"+call] = U["summarize"]({"source":"missing"}, {}, False)
            continue
        if agent in found:
            continue
        try:
            if metadata.get(call,agent) != agent:
                raise ValueError("conflicting worker identities")
            log = sidecar(folder,agent,".jsonl")
            if log.is_file():
                samples, links, done = claude_worker(log, session, agent, turn.get("_prompt"), seen)
                if samples:
                    found[agent] = U["summarize"]({"source":"log"}, samples, done)
                    queue.extend(links.items())
                    continue
            # A completed receipt can give an exact sum, not a call count or peak.
            usage = U["claude_usage"](receipt.get("usage") or {})
            if (receipt.get("status") == "completed" and usage and
                    receipt.get("totalTokens") == usage[0]+usage[1] and not log.exists()):
                found[agent] = dict(input=usage[0],output=usage[1],cached=usage[2],
                                    peak=None,calls=None,complete=True,source="receipt")
                continue
        except READ_ERRORS:
            pass
        found[agent] = U["summarize"]({"source":"missing"}, {}, False)
    return found


def collect(session, turn):
    if not turn.get("_links"):
        return {}
    if turn["_host"] == "codex":
        return codex(session,turn)
    return claude(session,turn)
