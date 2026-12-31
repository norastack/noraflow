"""Reduce one host invocation to a deliverable, never a verification verdict."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import sys


def structured(raw, fields):
    if isinstance(raw, str):
        # A single trailing JSON fence may follow a human-readable summary.
        if raw.count("```") == 2:
            match = re.search(r"(?:^|\n)\s*```(?:json)?\s*(.*?)\s*```\s*$", raw, re.S | re.I)
            if match:
                raw = match.group(1)
        try:
            raw = json.loads(raw)
        except ValueError:
            return None
    if isinstance(raw, dict) and raw and all(k in raw and raw[k] not in (None, "") for k in fields):
        return raw
    return None


class Completion:
    def __init__(self, fields, save_dir=None):
        self.fields = fields
        self.active = set()
        self.ended = set()
        self.failed = set()
        self.alias = {}
        self.final = None
        self.last = None
        self.error = None
        self.save_dir = save_dir
        self.saved = {}
        if save_dir:
            if not save_dir.is_absolute() or save_dir.resolve() != save_dir:
                raise ValueError("use a fresh absolute artifact directory")
            save_dir.mkdir(mode=0o700)

    def preserve(self, worker, raw):
        if not self.save_dir or not raw:
            return
        body = json.dumps(raw, ensure_ascii=False, sort_keys=True).encode()
        name = hashlib.sha256(body).hexdigest() + ".json"
        path = self.save_dir / name
        if not path.exists():
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
                out.write(body)
                out.flush()
                os.fsync(out.fileno())
        self.saved[worker] = name

    def start(self, worker):
        if worker and worker not in self.ended:
            self.active.add(worker)
            self.final = self.last = None

    def finish(self, worker, success, artifact=None):
        if not worker or worker not in self.active:
            return
        if success:
            self.preserve(worker, artifact)
        else:
            self.failed.add(worker)
        self.active.remove(worker)
        self.ended.add(worker)
        self.final = self.last = None

    def submit(self, raw):
        candidate = structured(raw, self.fields)
        if not self.active and candidate is not None:
            self.final = candidate

    def claude(self, row):
        if row.get("parent_tool_use_id") or row.get("isSidechain") or row.get("agentId"):
            return
        kind = row.get("type")
        sub = row.get("subtype")
        message = row.get("message")
        blocks = message.get("content", []) if isinstance(message,dict) else []
        if kind == "system":
            worker = row.get("tool_use_id") or self.alias.get(row.get("task_id"))
            if sub == "task_started" and worker:
                self.alias[row.get("task_id")] = worker
                self.start(worker)
            elif sub == "task_notification":
                self.finish(worker, row.get("status") == "completed", row.get("output") or row.get("summary"))
        elif kind == "user" and row.get("turnOrigin") == "task_notification" and row.get("promptSource") == "system":
            # Parse only the host envelope, never identifiers embedded in worker output.
            envelope, _, payload = str(blocks).partition("<result>")
            def tag(name):
                m = re.search(r"<" + name + r">([^<>]+)</" + name + ">", envelope)
                return m.group(1) if m else None
            worker = tag("tool-use-id") or self.alias.get(tag("task-id"))
            if tag("status") in ("completed","failed","stopped","cancelled"):
                self.finish(worker, tag("status") == "completed", payload.partition("</result>")[0])
        elif kind in ("assistant","user") and isinstance(blocks,list):
            for block in blocks:
                if not isinstance(block,dict):
                    continue
                if kind == "assistant" and block.get("type") == "tool_use" and block.get("name") in ("Agent","Task"):
                    self.start(block.get("id"))
                elif kind == "assistant" and block.get("type") == "text" and message.get("stop_reason") == "end_turn":
                    self.submit(block.get("text"))
                elif kind == "user" and block.get("type") == "tool_result":
                    receipt = row.get("tool_use_result") or row.get("toolUseResult") or {}
                    if not isinstance(receipt,dict):
                        continue
                    worker = block.get("tool_use_id")
                    if receipt.get("agentId"):
                        self.alias[receipt["agentId"]] = worker
                    if receipt.get("status") == "completed":
                        self.finish(worker, True, receipt.get("content") or block.get("content"))
                    elif block.get("is_error") or receipt.get("status") in ("failed","cancelled","stopped"):
                        self.finish(worker, False)
        elif kind == "result":
            if row.get("is_error") or sub != "success":
                self.error = "host stopped before delivery"
            else:
                self.submit(row.get("structured_output") or row.get("result"))

    def codex(self, row):
        event = row.get("payload", {}) if row.get("type") == "event_msg" else row
        kind = event.get("type")
        item = event.get("item", {})
        if kind in ("item_completed","item.completed") and item.get("type") == "SubAgentActivity":
            worker = item.get("agent_thread_id")
            state = item.get("kind")
            if state in ("started","interacted","resumed"):
                self.ended.discard(worker)
                self.start(worker)
            elif state in ("completed","failed","cancelled"):
                self.finish(worker, state == "completed", item.get("result"))
        elif kind == "item.completed" and item.get("type") == "agent_message":
            self.last = item.get("text")
        elif kind in ("turn.completed","task_complete"):
            self.submit(event.get("last_agent_message") or self.last)
        elif kind in ("turn.failed","turn_aborted","error"):
            self.error = "host stopped before delivery"

    def recover_claude(self, session):
        """Recover completed but unacknowledged outputs. Never promote them to a final answer."""
        usage = runpy.run_path(str(Path(__file__).with_name("usage.py")))
        path = usage["transcript"]("claude", session)
        if not path or not self.active:
            return
        directory = path.with_suffix("") / "subagents"
        if directory.resolve() != directory:
            return
        for meta in directory.glob("agent-*.meta.json"):
            if meta.is_symlink() or not meta.is_file():
                continue
            try:
                state = json.loads(meta.read_text())
                tool = state.get("toolUseId")
                if tool not in self.active or state.get("finished") is not True:
                    continue
                log = meta.with_name(meta.name[:-10] + ".jsonl")
                if log.is_symlink() or not log.is_file():
                    continue
                text = None
                for _, row in usage["records"](log,"claude"):
                    if row.get("agentId") != log.stem[6:] or row.get("sessionId") != session:
                        continue
                    msg = row.get("message") or {}
                    if row.get("type") == "assistant" and msg.get("stop_reason") == "end_turn":
                        for block in msg.get("content", []):
                            if isinstance(block,dict) and block.get("type") == "text":
                                text = block.get("text")
                if text:
                    self.preserve(tool, text)
            except (OSError, ValueError, TypeError, AttributeError):
                continue

    def result(self):
        common = dict(pending=sorted(self.active), failed=sorted(self.failed), artifacts=self.saved)
        if self.failed or self.error:
            return dict(common, next="not-delivered", reason=self.error or "worker failure")
        if self.active:
            return dict(common, next="wait-workers")
        if self.final is None:
            return dict(common, next="await-final")
        return dict(common, next="ready-for-verification", output=self.final)


def reduce_stream(host, rows, fields, save_dir=None, session=None):
    state = Completion(fields, save_dir)
    if host not in ("claude","codex"):
        raise ValueError("unknown host")
    if session and (host != "claude" or not save_dir):
        raise ValueError("recovery needs --host claude and --save-dir")
    bound = False
    for row in rows:
        if session:
            actual = row.get("sessionId") or row.get("session_id")
            if actual and actual != session:
                raise ValueError("session mismatch")
            bound |= actual == session
        if host == "claude":
            state.claude(row)
        else:
            state.codex(row)
    if session and bound:
        state.recover_claude(session)
    return state.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--host", choices=("codex","claude"), required=True)
    parser.add_argument("--require", nargs="+", required=True)
    parser.add_argument("--save-dir", type=Path)
    parser.add_argument("--claude-session", help="recover linked outputs for this session only")
    args = parser.parse_args()
    try:
        answer = reduce_stream(args.host, (json.loads(s) for s in sys.stdin if s.strip()),
                               args.require, args.save_dir, args.claude_session)
    except (ValueError, AttributeError, OSError, TypeError) as exc:
        answer = dict(next="not-delivered", reason=str(exc))
    print(json.dumps(answer, ensure_ascii=False))
    sys.exit(0 if answer["next"] == "ready-for-verification" else 1 if answer["next"] == "not-delivered" else 2)
