"""Replay only two explicitly trusted NoraFlow router directories, never arbitrary plan commands."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

LAB = runpy.run_path(str(Path(__file__).with_name("experiments.py")))
require = LAB["require"]


def source(folder):
    entries = {}
    for p in sorted(folder.glob("*.py")):
        require(p.is_file() and not p.is_symlink(), "supply regular source files")
        entries[p.name] = p.read_bytes()
    require("workflow.py" in entries, "expected a trusted skills/noraflow directory")
    revision = LAB["digest"]({name:hashlib.sha256(body).hexdigest() for name,body in entries.items()})
    return revision, entries


def replay(lock, roots):
    require(lock["plan"]["engine"] == "router", "a model experiment needs fresh model sessions")
    snapshots = {name:source(folder) for name,folder in roots.items()}
    results = []
    for ticket, (name, task, model, _) in LAB["assignments"](lock).items():
        revision, files = snapshots[name]
        require(revision == lock["plan"]["arms"][name]["revision"], "source drift")
        facts = lock["plan"]["tasks"][task]["input"]
        require(not (facts.get("playbook") == "no-prose" and facts.get("learning")),
                "no filesystem inventory in replay")
        with tempfile.TemporaryDirectory(prefix="ledger-") as scratch:
            root = Path(scratch)
            for path, body in files.items():
                (root/path).write_bytes(body)
            row = dict(ticket=ticket, model=model, revision=revision, status="failed")
            try:
                run = subprocess.run([sys.executable, "-I", "-B", "workflow.py"],
                                     cwd=root, input=LAB["encode"](facts), capture_output=True,
                                     env={"HOME":scratch, "PATH":os.defpath}, timeout=10)
                out = json.loads(run.stdout)
                if isinstance(out, dict) and run.returncode == int(out.get("next") == "blocked"):
                    trace = LAB["digest"]([ticket, revision, facts, out, run.returncode])
                    extra = set(p.name for p in root.iterdir()) - files.keys()
                    row.update(status="ok", output=out, audit=dict(trace=trace, opened=True, leaks=sorted(extra)))
            except (ValueError, subprocess.TimeoutExpired) as exc:
                row["reason"] = type(exc).__name__
            results.append(row)
    return dict(results=results, report=LAB["grade"](lock, results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("freeze","run"))
    parser.add_argument("--control", type=Path, required=True)
    parser.add_argument("--variant", type=Path, required=True)
    args = parser.parse_args()
    try:
        data = json.load(sys.stdin)
        roots = dict(control=args.control, variant=args.variant)
        if args.action == "freeze":
            data["arms"] = {name:dict(revision=source(path)[0]) for name,path in roots.items()}
            data.update(engine="router", mode="compare", models=["router"], repeats=1)
            result = LAB["freeze"](data)
        else:
            result = replay(data, roots)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
        parser.error(str(exc))
