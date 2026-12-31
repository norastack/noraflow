"""Explicit, local round journal. Store worker artifacts, never approval or model context."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile


def digest(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


def check(value, reason):
    if not value:
        raise ValueError(reason)


def private(path):
    check(not path.is_symlink(), "unsafe checkpoint path")
    if path.exists():
        check(path.stat().st_uid == os.getuid() and not path.stat().st_mode & 0o077,
              "checkpoint must be private")


def save(path, state):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
            temp = Path(out.name)
            json.dump(dict(state, digest=digest(state)), out, ensure_ascii=False, allow_nan=False)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def merge(previous, updates):
    """Accept an exact replay or a longer history, including a later parent check."""
    check(len(updates) >= len(previous), "cannot truncate past events")
    for old, new in zip(previous, updates):
        if old == new:
            continue
        check(old.get("status") == "reported" and not old.get("parent_check") and
              dict(old, parent_check=new.get("parent_check")) == new, "cannot replace past events")
    return updates


@contextmanager
def journal(name):
    check(re.fullmatch(r"[a-zA-Z0-9_-]{1,72}", name), "use a simple checkpoint name")
    base = Path(os.getenv("XDG_STATE_HOME") or Path.home()/".local/state")
    root = Path(os.getenv("NORAFLOW_ROUNDS_DIR") or base/"noraflow/rounds")
    check(root.is_absolute(), "checkpoint location must be absolute")
    private(root)
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    private(root)
    path, lock = root/(name+".json"), root/(name+".lock")
    private(lock)
    with os.fdopen(os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), "r+") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        private(path)
        state = {}
        if path.exists():
            state = json.loads(path.read_text())
            saved = state.pop("digest")
            check(saved == digest(state), "damaged checkpoint")
        yield path, state


def coordinate(dispatch, name, team, facts, action, host, strategies):
    if not name:
        return dispatch(team, facts, action, host, strategies)
    with journal(name) as (path, old):
        prior = old.get("events", [])
        patch = team.get("append", [])
        check(isinstance(patch, list) and not ("events" in team and "append" in team),
              "pass a complete history or append, not both")
        events = merge(prior, team.get("events", prior + patch))
        budget = dict(team.get("budget", {}))
        budget.setdefault("spent", old.get("spent", 0))
        check(budget["spent"] >= old.get("spent",0), "budget consumption cannot decrease")
        request = dict(team, events=events, budget=budget)
        result = dispatch(request, facts, action, host, strategies)
        run = result["run"]
        check(not old or run == old["run"], "stale checkpoint: revision or brief changed")
        state = dict(run=run, revision=facts["revision"], events=events, spent=budget["spent"])
        if state != old:
            save(path, state)
        artifacts = {}
        for event in events:
            if event["status"] == "reported" and event.get("revision") == facts["revision"]:
                artifact = event.get("artifact")
                if artifact is not None:
                    artifacts[event["id"]] = digest(artifact)
        result["checkpoint"] = dict(name=name, events=len(events), artifacts=artifacts)
        return result


def retrieve(name, run, worker_id):
    with journal(name) as (_, state):
        check(state.get("run") == run and run, "unknown or stale round")
        for event in reversed(state["events"]):
            if (event["id"] == worker_id and event["status"] == "reported"
                    and event.get("revision") == state.get("revision") and "artifact" in event):
                return dict(id=worker_id, revision=event["revision"], artifact=event["artifact"],
                            digest=digest(event["artifact"]))
        raise ValueError("no artifact for this worker")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("run")
    parser.add_argument("worker_id")
    try:
        print(json.dumps(retrieve(**vars(parser.parse_args())), ensure_ascii=False))
    except (KeyError, ValueError, OSError) as exc:
        parser.error(str(exc))
