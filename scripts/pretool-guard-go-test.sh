#!/usr/bin/env bash
# PreToolUse hook for Claude Code & Codex CLI.
# Denies raw `go test -race` invocations so parallel sessions route through
# `go-test-guarded` (cross-session flock + host resource gate) instead of thrashing swap.
# Fails open (exit 0 with empty stdout) on non-matching commands or malformed input.
set -euo pipefail

if ! command -v python3 >/dev/null 2>&1; then
  exit 0
fi

exec python3 -c '
import json
import os
import re
import shlex
import sys

SHELL_TOOLS = {"Bash", "bash", "shell", "exec_command", "run_shell_command"}
TRUTHY = {"1", "true", "yes", "on"}
FALSY = {"0", "false", "no", "off"}
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=(.*)$")
HEREDOC_RE = re.compile(r"<<-?\s*[\x27\"]?([A-Za-z_][A-Za-z0-9_]*)[\x27\"]?")


def strip_heredocs(cmd: str) -> str:
    """Remove heredoc body lines so embedded docs/comments never trigger false positives."""
    lines = cmd.splitlines()
    out = []
    pending_delims = []
    for line in lines:
        if pending_delims:
            if line.strip() == pending_delims[0]:
                pending_delims.pop(0)
            continue
        out.append(line)
        for m in HEREDOC_RE.finditer(line):
            pending_delims.append(m.group(1))
    return "\n".join(out)


def split_segments(cmd: str):
    """Split a shell command into simple command token lists."""
    cleaned = strip_heredocs(cmd)
    lexer = shlex.shlex(cleaned, posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = "#"
    segments = []
    cur = []
    try:
        for tok in lexer:
            if tok in (";", "&&", "||", "|", "&", "(", ")") or tok.strip("\n") == "":
                if cur:
                    segments.append(cur)
                    cur = []
            else:
                cur.append(tok)
    except ValueError:
        return []
    if cur:
        segments.append(cur)
    return segments


def strip_wrappers(tokens):
    """Strip leading env assignments and transparent prefixes, returning (env_map, rest)."""
    env_map = {}
    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        m = ENV_ASSIGN_RE.match(tok)
        if m:
            key, val = tok.split("=", 1)
            env_map[key] = val
            i += 1
            continue
        base = os.path.basename(tok)
        if base in ("env", "command", "nohup", "time"):
            i += 1
            while i < n and tokens[i].startswith("-"):
                flag = tokens[i]
                i += 1
                if base == "env" and flag in ("-u", "-C", "--chdir") and i < n:
                    i += 1
            continue
        if base == "nice":
            i += 1
            while i < n and tokens[i].startswith("-"):
                flag = tokens[i]
                i += 1
                if flag == "-n" and i < n:
                    i += 1
            continue
        if base == "ionice":
            i += 1
            while i < n and tokens[i].startswith("-"):
                flag = tokens[i]
                i += 1
                if flag in ("-c", "-n") and i < n:
                    i += 1
            continue
        if base == "timeout":
            i += 1
            while i < n and tokens[i].startswith("-"):
                flag = tokens[i]
                i += 1
                if flag in ("-k", "-s", "--kill-after", "--signal") and i < n:
                    i += 1
            if i < n:
                i += 1
            continue
        if base == "sudo":
            i += 1
            while i < n and tokens[i].startswith("-"):
                flag = tokens[i]
                i += 1
                if flag in ("-u", "-g", "-C", "-h", "-p") and i < n:
                    i += 1
            continue
        break
    return env_map, tokens[i:]


def has_raw_go_test_race(command: str) -> bool:
    for seg in split_segments(command):
        env_map, rest = strip_wrappers(seg)
        if len(rest) < 3:
            continue
        if env_map.get("CI", "").lower() in TRUTHY:
            continue
        if env_map.get("GO_TEST_GUARD", "").lower() in FALSY:
            continue
        exe = os.path.basename(rest[0])
        if exe != "go" or rest[1] != "test":
            continue
        for arg in rest[2:]:
            if arg in ("--", "-args"):
                break
            if arg in ("-race", "--race", "-race=true", "--race=true", "-race=1", "--race=1"):
                return True
    return False


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    if not isinstance(payload, dict):
        return 0
    tool_name = payload.get("tool_name", "")
    if tool_name not in SHELL_TOOLS:
        return 0
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0
    command = tool_input.get("command") or tool_input.get("cmd") or ""
    if not isinstance(command, str) or "go" not in command or "race" not in command:
        return 0

    if has_raw_go_test_race(command):
        reason = (
            "Blocked raw `go test -race` to prevent multi-session RAM/swap thrashing. "
            "Run via `go-test-guarded` (or `~/.local/bin/go-test-guarded`), e.g. "
            "`go-test-guarded -race -count=1 ./...`, or use `make test` / `invar verify`. "
            "If you intentionally want to bypass the host resource guard, prefix with `GO_TEST_GUARD=off`."
        )
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'
