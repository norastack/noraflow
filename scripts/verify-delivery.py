#!/usr/bin/env python3
"""Read-only PR/main gate. Invoke from a trusted NoraFlow checkout, not the candidate."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

HOME = Path(__file__).resolve().parent
GATE = runpy.run_path(str(HOME.parent / "skills/noraflow/gate.py"))
ENGINEERING = runpy.run_path(str(HOME.parent / "skills/noraflow/engineering.py"))
RECEIPT = ".noraflow/delivery.json"
KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,120}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args])


def revision():
    return GATE["index_digest"](git("ls-files", "-s", "-z"))


def validate(data, project, expected, high_risk=False):
    require(isinstance(data, dict) and data.get("schema") == 1, "invalid delivery schema")
    require(data.get("project") == project, "receipt project mismatch")
    change = data.get("change_id","")
    require(isinstance(change,str) and KEY.fullmatch(change) and ".." not in change, "invalid change ID")
    tier = data.get("risk_level")
    require(tier in ("L1", "L2", "L3"), "invalid risk level")
    require(tier!="L1" or data.get("impacts")==[], "L1 requires an explicit no-impact declaration")
    require(isinstance(data.get("impacts"),list), "declare impacts, even if empty")
    require(not high_risk or tier == "L3", "contract or module changes require L3")
    draft = data["draft"]
    require(draft.get("criteria") and draft.get("ids") and draft.get("scope"), "missing acceptance criteria")
    require(data["acceptance"].get("authorization") == "implement", "implementation not authorized")
    # Never permit caller flags such as mechanical, demo or read_only to bypass validation.
    request = {k:data[k] for k in ("project","change_id","risk_level","draft","acceptance","prd","research",
        "approval_version","approval_project","approval_change_id","spec_approved","design_approval",
        "scope_approval_version","scope_approval_project","scope_approval_change_id","scope_approval",
        "rollback_approval","impacts","options","technical_decision") if k in data}
    result = GATE["route"](request)
    require(result.get("next") == "build", "NoraFlow gate: "+str(result.get("next")))
    require(data["prd"].get("ref") and data["prd"].get("criteria")==draft["criteria"] and
            data["acceptance"].get("criteria")==draft["criteria"],"missing or mismatched PRD / acceptance")
    ledger = data["verification"]
    require(ledger.get("version")==draft["version"] and ledger.get("revision")==expected,"stale proof revision")
    require(set(ledger["required"]) == set(draft["ids"]), "acceptance IDs missing from proof")
    require(len(ledger["rows"])==len(draft["ids"]) and all(row.get("id") in draft["ids"] for row in ledger["rows"]),
            "missing, duplicate or extra evidence row")
    checked = GATE["proof"](ledger)
    require(checked["ready"], "proof blocked: "+str(checked["blocked"]))
    workflow = data.get("workflow") or {}
    if workflow.get("quality_version") is not None:
        require(workflow["quality_version"] == 1, "unknown quality protocol")
        require(ENGINEERING["review"](data["review"], expected)["passed"], "unresolved review")
        book = workflow["playbook"]
        if book in ("bug-fix", "incident", "performance"):
            diagnosis = data["diagnosis"]
            require(ENGINEERING["diagnosis"](diagnosis, tier) is None, "incomplete diagnosis")
            if book == "performance":
                require(ENGINEERING["benchmark"](data["benchmark"], expected)["accepted"], "benchmark missed")
            else:
                require(ENGINEERING["regression"](diagnosis, expected), "reproduction mismatch")
    return change


def high_risk(base):
    require(re.fullmatch(r'[0-9a-f]{40}',base), "base must be an exact commit ID")
    names = git("diff","--cached","--name-only","--no-renames","-z",base,"--").decode().split("\0")
    for p in names:
        if p.startswith(".invar/") and not p.startswith((".invar/codemap/",".invar/hooks/")):
            return True
        if p=="go.mod" or p.endswith("/go.mod"):
            return True
    return False


def check_file(name):
    path=Path(name)
    require(path.is_file() and not path.is_symlink() and not any(q.is_symlink() for q in path.parents), "missing or unsafe file: "+name)
    git("ls-files","--error-unmatch","--",name)
    return path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--project",required=True)
    parser.add_argument("--base")
    parser.add_argument("--revision-only",action="store_true")
    parser.add_argument("--go-map",action="store_true")
    args=parser.parse_args()
    require(not git("rev-parse","--show-prefix").strip(), "run from repository root")
    require(KEY.fullmatch(args.project), "invalid project")
    expected=revision()
    if args.revision_only:
        print(expected)
        return
    require(not git("diff","--name-only","-z") and not git("ls-files","--others","--exclude-standard","-z"),"unindexed changes")
    data=json.loads(check_file(RECEIPT).read_bytes())
    require(args.base,"explicit base commit required")
    change=validate(data,args.project,expected,high_risk(args.base))
    if data["risk_level"]!="L1":
        folder="openspec/changes/"+change
        if not Path(folder).is_dir():
            matches=[p for p in Path("openspec/changes/archive").glob("*-"+change) if p.is_dir()]
            require(len(matches)==1,"missing or ambiguous OpenSpec change")
            folder=str(matches[0])
        for f in ["proposal.md","design.md","tasks.md","meta.yaml"]:
            check_file(folder+"/"+f)
        require(data["prd"]["ref"]==folder+"/proposal.md","PRD reference must match this change")
        import yaml
        meta=yaml.safe_load(Path(folder,"meta.yaml").read_bytes())
        require(meta["change_id"]==change and meta["risk_level"]==data["risk_level"] and
                meta["acceptance"]==data["acceptance"],"OpenSpec receipt mismatch")
        require(meta["stage"] in ("verified","pr_open","archived"), "verification stage incomplete")
        if args.go_map:
            require(meta.get("evidence_digest")==data.get("evidence_digest"),"T3 digest does not match change metadata")
        for key in ("project","prd","research","approval_project","approval_change_id","approval_version","spec_approved","design_approval"):
            require(meta.get(key)==data.get(key),"OpenSpec mismatch: "+key)
        for field in ("quality_version", "playbook"):
            if (meta.get("workflow") or {}).get("quality_version") is not None:
                require(meta["workflow"][field] == data["workflow"][field], "workflow mismatch")
        require(meta.get("technical_decision") == data.get("technical_decision"),
                "OpenSpec technical decision mismatch")
        if data.get("technical_decision") is not None:
            root = Path(folder)
            specs = sorted((root / "specs").rglob("*.md"))
            require(specs, "missing delegated specifications")
            files = {str(p.relative_to(root)): check_file(str(p)).read_text()
                     for p in [root/"proposal.md", root/"design.md", root/"tasks.md", *specs]}
            require(GATE["design_digest"](files) == data["technical_decision"]["digest"],
                    "delegated design changed")
        if data["risk_level"]=="L3":
            for key in ("scope_approval","scope_approval_project","scope_approval_change_id","scope_approval_version","rollback_approval"):
                require(meta.get(key)==data.get(key),"L3 metadata mismatch: "+key)
        tasks=Path(folder,"tasks.md").read_text()
        require(re.search(r"(?m)^\s*- \[[xX]\]",tasks) and not re.search(r"(?m)^\s*- \[ \]",tasks),"unfinished tasks")
        if "/archive/" not in folder:
            subprocess.run(["openspec","validate",change,"--strict","--no-interactive"],check=True)
    if args.go_map:
        require(data.get("invar_enabled") is True,"missing Invar record")
        require(re.fullmatch("sha256:[0-9a-f]{64}",data.get("evidence_digest","")), "missing T3 evidence digest")
        check_file(".invar/config.yaml")
        subprocess.run([str(HOME/"finish-code-map.sh"),"--check"],check=True,env=dict(os.environ,CI="true"))
    print("NoraFlow delivery evidence verified",args.project,change,expected)


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.CalledProcessError) as e:
        sys.exit("NoraFlow blocked: "+str(e))
