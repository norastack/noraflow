"""Apply the installed Invar T1/T2 checks to file tools without executing project hooks."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


def targets(event):
    raw = event.get("tool_input")
    if isinstance(raw, str):
        raw = {"patch":raw}
    if not isinstance(raw,dict):
        return []
    result = [raw.get("file_path") or raw.get("path")]
    for key in ("patch","input","command"):
        if isinstance(raw.get(key),str):
            result.extend(re.findall(r"(?m)^\*\*\* (?:Update File|Add File|Delete File|Move to): (.+)$",raw[key]))
    return list(dict.fromkeys(x for x in result if isinstance(x,str) and x))


def main():
    data = json.load(sys.stdin)
    if data.get("tool_name") not in ("apply_patch","Write","Edit","MultiEdit"):
        return
    stage = data.get("hook_event_name")
    if stage not in ("PreToolUse","PostToolUse"):
        return
    cwd = Path(data["cwd"]).resolve()
    binary = Path.home()/".local/bin/invar"
    if not binary.is_file():
        binary = shutil.which("invar")
    checked = set()
    for name in targets(data):
        f = (cwd / name).resolve()
        for root in f.parents:
            if (root/".invar/config.yaml").is_file():
                break
            if (root/".git").exists():
                root = None
                break
        else:
            root = None
        if not root:
            continue
        rel = str(f.relative_to(root))
        if stage=="PreToolUse":
            command=["guard","--pre-write",rel]
        elif f.is_file() and f.suffix in (".go",".yaml",".yml"):
            command=["check","--profile","edit","--file",rel]
        else:
            continue
        if (root,rel) in checked:
            continue
        checked.add((root,rel))
        if not binary:
            sys.exit("invar missing for governed project")
        result=subprocess.run([binary,"-C",root,*command], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=18)
        if result.returncode:
            print("Invar "+stage+" failed. Review the target file and verifier output.",file=sys.stderr)
            sys.exit(2)


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,KeyError,subprocess.TimeoutExpired) as exc:
        print("Invar hook error:",type(exc).__name__,file=sys.stderr)
        sys.exit(2)
