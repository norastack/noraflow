"""Run trusted static checks on the selected candidate files, including hidden paths."""

import json
import subprocess
import sys
from pathlib import Path

import yaml
from privacy import rules

paths = json.load(sys.stdin)
skills = list(Path("skills").glob("*/SKILL.md"))
if not skills:
    raise SystemExit("no skills found")
for name in paths:
    p = Path(name)
    if p.is_symlink():
        raise SystemExit(f"unexpected symlink {name}")
    if not p.exists():
        continue
    text = p.read_text()
    if name.endswith(".sh") or text.startswith("#!/usr/bin/env bash"):
        subprocess.run(["bash", "-n", "--", name], check=True)
    if name.endswith(".py"):
        compile(text, name, "exec")
    if name.endswith((".yaml", ".yml")):
        yaml.safe_load(text)
    if name.endswith((".json", ".json.tmpl")):
        json.loads(text)
    if name.endswith("/SKILL.md"):
        if not text.startswith("---\n") or "\n---\n" not in text:
            raise SystemExit(f"{name}: malformed frontmatter")
        header = yaml.safe_load(text.split("\n---\n", 1)[0])
        if (
            header.get("name") != p.parent.name
            or not isinstance(header.get("description"), str)
            or not header["description"].strip()
        ):
            raise SystemExit(f"{name}: bad skill name or description")
    for line_no, line in enumerate(text.splitlines(), 1):
        for label, rule in rules:
            if rule.search(line):
                raise SystemExit(f"{name}:{line_no}: {label}")
for hook in ["pre-commit", "pre-push"]:
    p = Path("templates/githooks") / hook
    if not p.is_file() or p.stat().st_mode & 0o111 == 0:
        raise SystemExit(f"missing or non-executable {p}")
print("syntax, frontmatter, hook modes and privacy checked:", len(paths), "paths")
