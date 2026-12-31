"""Read token metadata for the invoking session and explicitly linked workers. Never return transcript text."""
import hashlib
import json
import os
from pathlib import Path
import re

SESSION = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")


def identity():
    # A Claude tool may inherit CODEX_THREAD_ID from a parent shell.
    for host, name in (("claude", "CLAUDE_CODE_SESSION_ID"), ("codex", "CODEX_THREAD_ID"),
                       ("codex", "CODEX_SESSION_ID")):
        value = os.environ.get(name, "")
        if SESSION.fullmatch(value):
            return host, value
    return None


def transcript(host, session):
    if not SESSION.fullmatch(session):
        return None
    home = Path.home()
    if host == "codex":
        roots = [Path(os.environ["CODEX_HOME"])] if os.getenv("CODEX_HOME") else [
            home/".codex-desktop", home/".codex"]
        pattern = "sessions/????/??/??/*-" + session + ".jsonl"
    elif host == "claude":
        roots = [Path(os.getenv("CLAUDE_CONFIG_DIR") or home/".claude")]
        pattern = "projects/*/" + session + ".jsonl"
    else:
        return None
    matches = {p for root in roots for p in root.glob(pattern)
               if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve())}
    return matches.pop() if len(matches) == 1 else None


def values(usage, *keys):
    numbers = tuple(usage.get(k) for k in keys)
    if all(type(n) is int and 0 <= n < 2**60 for n in numbers):
        return numbers


def codex_events(source, child=False):
    previous = None
    for offset, record in source:
        if record.get("type") == "session_meta":
            source_info = record.get("payload", {}).get("source")
            if isinstance(source_info, dict) and source_info.get("subagent"):
                if not child:
                    yield "worker", None, None
                    return
            continue
        if record.get("type") != "event_msg":
            continue
        event = record["payload"]
        kind = event.get("type")
        if kind == "task_started":
            if not child:
                previous = None
            yield "start", event.get("turn_id") or offset, offset
            if child:
                attr = event.get("turn_attribution") or {}
                yield "parent", attr.get("parent_turn_id"), event.get("root_turn_id") or attr.get("root_turn_id")
        elif kind == "item_completed" and event.get("item", {}).get("type") == "SubAgentActivity":
            item = event["item"]
            yield "link", item.get("agent_thread_id"), item.get("kind")
        elif kind == "collab_agent_spawn_end" and event.get("new_thread_id"):
            yield "link", event["new_thread_id"], "started"
        elif kind in ("task_complete", "turn_aborted"):
            yield "end", None, None
        elif kind == "token_count" and event.get("info"):
            info = event["info"]
            total = info.get("total_token_usage") or {}
            totals = values(total, "input_tokens", "output_tokens")
            if totals is not None and totals == previous:
                continue
            previous = totals
            usage = info.get("last_token_usage") or {}
            counts = values(usage, "input_tokens", "output_tokens")
            if counts is None:
                yield "sample", offset, None
                continue
            cached = values(usage, "cached_input_tokens")
            window = values(info, "model_context_window")
            yield "sample", offset, (*counts, cached[0] if cached else None,
                                     window[0] if window else None)


def claude_usage(usage):
    counts = values(usage, "input_tokens", "output_tokens")
    caches = values(usage, "cache_read_input_tokens", "cache_creation_input_tokens")
    if counts is None or caches is None:
        return None
    return counts[0] + sum(caches), counts[1], caches[0], None


def claude_events(source, child=False):
    for offset, record in source:
        if record.get("isMeta") or (not child and (record.get("isSidechain") or record.get("agentId"))):
            continue
        kind = record.get("type")
        msg = record.get("message") or {}
        content = msg.get("content")
        for block in content if isinstance(content, list) else ():
            if not isinstance(block, dict):
                continue
            if kind == "assistant" and block.get("type") == "tool_use" and block.get("name") in ("Agent","Task"):
                yield "link", block.get("id"), None
            if kind == "user" and block.get("type") == "tool_result":
                result = record.get("toolUseResult")
                if isinstance(result, dict) and result.get("agentId"):
                    yield "receipt", block.get("tool_use_id"), {
                        k:result.get(k) for k in ("agentId", "status", "usage", "totalTokens")}
        if kind == "user":
            # Async completion is part of the same user request. Keep the
            # following synthesis tokens, but don't invent a user interaction.
            if record.get("turnOrigin") == "task_notification" and record.get("promptSource") == "system":
                continue
            if isinstance(content, str) or (isinstance(content, list) and
                    any(b.get("type") in ("text","image") for b in content if isinstance(b, dict))
                    and not any(b.get("type") == "tool_result" for b in content if isinstance(b, dict))):
                yield "start", record.get("uuid") or offset, offset
                yield "prompt", record.get("promptId"), None
        elif kind == "assistant":
            uid = msg.get("id") or record.get("requestId")
            yield "sample", uid or offset, claude_usage(msg.get("usage") or {}) if uid else None
            if msg.get("stop_reason") in ("end_turn", "max_tokens", "stop_sequence"):
                yield "end", None, None
        elif kind == "system" and record.get("subtype") == "stop_hook_summary":
            yield "end", None, None


def records(path, host, start=0):
    with path.open("rb") as stream:
        stream.seek(start if start <= path.stat().st_size else 0)
        while True:
            pos = stream.tell()
            line = stream.readline()
            if not line or not line.endswith(b"\n"):
                break
            if host == "codex" and b'"event_msg"' not in line[:160] and b'"session_meta"' not in line[:160]:
                continue
            record = json.loads(line)
            if isinstance(record, dict):
                yield pos, record


def turns(host, session, start=0):
    path = transcript(host, session)
    if path is None:
        return
    reader = codex_events if host == "codex" else claude_events
    current = None
    samples = {}
    for kind, uid, sample in reader(records(path,host,start)):
        if kind == "worker":
            yield {"worker": True}
            return
        if kind == "start":
            if current:
                yield summarize(current, samples, True)
            turn = hashlib.sha256(f"{host}:{session}:{uid}".encode()).hexdigest()
            current = dict(turn=turn, complete=False, offset=sample,
                           _host=host, _id=uid, _links={}, _prompt=None)
            samples = {}
        elif current and kind == "prompt":
            current["_prompt"] = uid
        elif current and kind in ("link", "receipt"):
            link(current["_links"], kind, uid, sample)
        elif current and kind == "end":
            current["complete"] = True
        elif current and kind == "sample":
            samples[uid] = sample
    if current:
        yield summarize(current, samples, current["complete"])


def link(links, kind, uid, data):
    if not uid or not isinstance(uid, str):
        return
    if kind == "receipt":
        if uid in links:
            links[uid] = data
    elif data in ("started", "interacted", "resumed"):
        links[uid] = data
    else:
        links.setdefault(uid, data)


def summarize(current, samples, complete):
    result = dict(current, complete=complete, input=None, output=None, cached=None,
                  peak=None, peak_pct=None, calls=None)
    if current.get("_host") == "claude" and current.get("_links"):
        result["_seen"] = set(samples)
    if not samples or None in samples.values():
        return result
    items = list(samples.values())
    if any(cache is not None and cache > inputs for inputs, _, cache, _ in items):
        return result
    ratios = [100*i/window for i, _, _, window in items if window]
    return dict(result, calls=len(items), input=sum(r[0] for r in items),
                output=sum(r[1] for r in items), peak=max(r[0] for r in items),
                peak_pct=round(max(ratios), 2) if len(ratios) == len(items) else None,
                cached=sum(r[2] for r in items) if all(r[2] is not None for r in items) else None)
