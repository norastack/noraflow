"""Read-only learning reports. Model-extracted observations are data, never commands."""
from collections import defaultdict
from pathlib import Path
import re
import runpy

HOME = Path(__file__).resolve().parent
GATE = runpy.run_path(str(HOME / "gate.py"))
LAB = runpy.run_path(str(HOME / "experiments.py"))
require, text, digest = (LAB[k] for k in ("require", "text", "digest"))
LEVELS = ("architecture", "types", "check", "test", "workflow")
METHODS = dict(architecture="structure", types="types", check="check", test="test", workflow="workflow")


def reflect(data):
    groups = dict(accepted=[], rejected=[], backlog=[])
    seen = set()
    require(isinstance(data["findings"], list), "expected a list of observations")
    for finding in data["findings"]:
        require(GATE["filled"](finding, "problem", "proposal", "skill", "source", "scope"),
                "incomplete reflection")
        skill = finding["skill"]
        require(re.fullmatch(r"noraflow(?:-[a-z]+)?", skill), "unknown skill")
        folder = HOME.parent / skill
        source = folder / "SKILL.md"
        require(source.is_file() and source.resolve() == source, "no local skill source")
        body = source.read_text()
        normalized = " ".join(finding["proposal"].split()).casefold()
        key = (skill, normalized)
        item = dict(finding, target="skills/" + skill + "/SKILL.md", revision=digest(body))
        if finding.get("durable") is not True or not text(finding.get("behavior_change")):
            groups["rejected"].append(dict(item, reason="transient or no change in behavior"))
        elif key in seen or normalized in " ".join(body.split()).casefold() or finding.get("covered") is True:
            groups["rejected"].append(dict(item, reason="already covered"))
        elif finding.get("enforceable") is True:
            seen.add(key)
            groups["backlog"].append(dict(item, route="correct"))
        elif finding.get("used") is True or finding.get("missed_trigger") is True:
            seen.add(key)
            groups["accepted"].append(dict(item, section="description" if finding.get("missed_trigger") else "instructions"))
        else:
            groups["rejected"].append(dict(item, reason="unrelated skill"))
    return groups


def correct(data):
    classes = defaultdict(list)
    for event in data["events"]:
        require(GATE["filled"](event, "rule", "condition", "gap", "domain", "event", "evidence"),
                "unattributed incident")
        classes[tuple(event[k] for k in ("domain","rule","condition","gap"))].append(event)
    rows = []
    for root, events in classes.items():
        identity = digest(root)
        fix = data.get("fixes", {}).get(identity, {})
        level = fix.get("level")
        if fix:
            require(level in LEVELS and all(text(fix.get("higher", {}).get(k))
                    for k in LEVELS[:LEVELS.index(level)]), "explain why higher controls cannot work")
            require(GATE["filled"](fix, "command", "signal", "observed", "enforcement")
                    and fix["signal"] == fix["observed"] and fix.get("restored") is True
                    and text(fix.get("negative")) and fix["negative"] != fix.get("positive"),
                    "prove the original failure and recovery")
            fix = dict(fix, method=METHODS[level])
        status = GATE["incidents"](dict(events=events, fix=fix))
        require(status["state"] != "unattributed", "check incident attribution")
        rows.append(dict(status, id=identity, domain=root[0], rule=root[1], condition=root[2], gap=root[3],
                         level=level, enforcement=fix.get("enforcement"), command=fix.get("command"),
                         evidence=[e["evidence"] for e in events], higher=fix.get("higher", {})))
    require(set(data.get("fixes", {})) <= {r["id"] for r in rows}, "unknown correction")
    return dict(rules=sorted(rows, key=lambda r: -r["count"]),
                unresolved=[r["id"] for r in rows if r["state"] not in ("closed", "regression")])


PROTECTED = re.compile(r"权限|授权|审批|安全|凭据|密钥|删除|隐私|部署|发布|不可逆|生产|回滚|"
                       r"只读|禁止|不得|风险|令牌|认证|门禁|合并|推送|资源|运行时|"
                       r"\b(auth\w*|consent|secrets?|credentials?|permissions?|approv\w*|must|never|"
                       r"security|privacy|deploy\w*|delete|read.only|rollback|production|push|merge|guard\w*)\b", re.I)
DEFAULT_PATHS = ("AGENTS.md","CLAUDE.md","skills",".agents/skills",".claude/skills",".claude/rules",
                 ".cursor/rules",".cursor/skills","rules","docs/ARCHITECTURE.md","openspec/specs")


def files(root, paths):
    require(root and root.is_dir(), "inventory needs --repo")
    require(isinstance(paths, list) and paths, "provide relative documents or directories")
    selected = set()
    for path in paths:
        require(text(path) and not Path(path).is_absolute() and ".." not in Path(path).parts, "unsafe path")
        target = root / path
        require(target.resolve() == target, "symlink outside scope")
        if not target.exists() and path in DEFAULT_PATHS:
            continue
        require(target.exists(), "missing path: " + path)
        for file in target.rglob("*") if target.is_dir() else [target]:
            if file.suffix.lower() not in (".md", ".mdc") or not file.is_file():
                continue
            require(file.resolve() == file and ".git" not in file.relative_to(root).parts,
                    "unsafe document")
            selected.add(file)
    return sorted(selected)


def claim_lines(lines):
    """Skip Markdown scaffolding, preserving original line numbers and literal claim text."""
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                if any(re.match(r"^[\w.-]+\s*:", line) for line in lines[1:i]):
                    start = i + 1
                break
    fence = ""
    for n, line in enumerate(lines[start:], start + 1):
        value = line.strip()
        if fence:
            if value.startswith(fence) and not value.strip(fence[0]):
                fence = ""
            continue
        marker = re.match(r"^`{3,}|^~{3,}", value)
        if marker:
            fence = marker.group()
            continue
        if not value or value.startswith(("#", "<!--")) or re.fullmatch(r"(>\s*)+", value):
            continue
        if re.fullmatch(r"([-*_])(?:\s*\1){2,}", value):
            continue
        if "|" in value and all(re.fullmatch(r":?-+:?", cell.strip())
                                for cell in value.strip("|").split("|")):
            continue
        yield n, value


def inventory(root, data):
    """Classify candidate lines for manual claim review. No deletion is performed."""
    paths = data.get("paths", list(DEFAULT_PATHS))
    claims, sizes, duplicates, documents = {}, {}, {}, {}
    labels = data.get("labels", {})
    for file in files(root, paths):
        path = file.relative_to(root).as_posix()
        raw = file.read_bytes()
        sizes[path] = len(raw)
        documents[path] = raw.decode().splitlines(keepends=True)
        for line, value in claim_lines(documents[path]):
            ref = f"{path}:{line}"
            key = digest([ref, value])
            label = labels.get(key, {})
            category = label.get("class", "unclassified")
            require(category in ("unclassified","protected","restatement","enforceable","judgment"),
                    "unknown claim class")
            if PROTECTED.search(value):
                category = "protected"
            action = "retain"
            if category in ("restatement", "enforceable"):
                action = "propose-replace" if (
                    GATE["filled"](label, "enforcement", "negative", "positive", "command")
                    and label["negative"] != label["positive"] and label.get("verified") is True
                ) else "prove-enforcement"
            elif category == "judgment":
                action = "ablate"
            prior = duplicates.setdefault(" ".join(value.split()).casefold(), ref)
            claims[key] = dict(location=ref, claim=value, category=category, action=action,
                               duplicate=prior if prior != ref else None)
    require(set(labels) <= set(claims), "stale claim labels")
    result = dict(files=sizes, total_bytes=sum(sizes.values()), claims=claims,
                  revision=digest(documents))
    if "before" in data:
        old = data["before"]
        require(all(type(n) is int and n >= 0 for n in old.values()), "invalid prior byte count")
        result["byte_delta"] = {k:sizes.get(k, 0)-old.get(k, 0) for k in set(old)|set(sizes)}
    if "ablation" in data:
        result["ablation"] = ablation(data["ablation"], documents, claims, result["revision"])
    return result


def ablation(request, docs, claims, revision):
    """Ablate only selected judgment lines. Recheck file identity at recommendation time."""
    require(request["revision"] == revision, "inventory drift")
    cuts = {name:set(request[name]) for name in ("domain", "minimal")}
    require(cuts["domain"] and cuts["domain"] < cuts["minimal"], "use nested reductions")
    require(all(claims[k]["action"] == "ablate" for k in cuts["minimal"]),
            "protect constraints and unclassified claims")
    arms = {}
    for name in ("full", "domain", "minimal"):
        omit = {claims[k]["location"] for k in cuts.get(name, [])}
        instructions = "\n".join("".join(line for n,line in enumerate(lines,1)
                                 if f"{path}:{n}" not in omit) for path,lines in docs.items())
        arms[name] = dict(instructions=instructions, revision=digest([revision, sorted(omit)]))
    if "lock" not in request:
        plan = dict(request["plan"], arms=arms, mode="ablate", engine="model")
        return LAB["freeze"](plan)
    lock = request["lock"]
    require(lock["plan"]["arms"] == arms and lock["plan"]["mode"] == "ablate", "arm drift")
    result = LAB["grade"](lock, request["results"])
    result["proposed_removals"] = sorted(cuts.get(result["selected"], []))
    return result


def evaluate(data):
    op = data.get("action", "freeze")
    if op == "freeze":
        return LAB["freeze"](data["plan"])
    if op == "collect":
        fields = data.get("fields")
        require(isinstance(fields,list) and fields and all(map(text,fields)), "declare output fields")
        require(isinstance(data.get("events"),list), "provide one invocation's ordered events")
        reducer = runpy.run_path(str(HOME/"completion.py"))["reduce_stream"]
        return reducer(data["host"], data["events"], fields)
    lock = data["lock"]
    if op == "packets":
        return dict(packets=LAB["packets"](lock))
    if op == "pairs":
        return dict(pairs=sorted((p for _,_,p in LAB["blind_pairs"](lock, data["results"])),
                                 key=lambda p: p["ticket"]))
    require(op == "grade", "unknown experiment action")
    return LAB["grade"](lock, data["results"], data.get("votes"))


def run(book, data, root=None):
    if book == "eval":
        return evaluate(data)
    if book == "reflect":
        return reflect(data)
    if book == "correct":
        return correct(data)
    if book == "no-prose":
        return inventory(root, data)
    raise ValueError("unknown learning flow")
