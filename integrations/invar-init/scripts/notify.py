"""PostToolUse context for a completed Invar initialization. No disk or process access."""
import json
import os
import re
import shlex
import sys

NOTICE = (
    "Invar reports pending business explanations. For the authorized initialization "
    "just performed, follow the global invar-init skill in this same session now. "
    "Use the same worktree, verify invar codemap check, read invar codemap semantics "
    "plan, inspect evidence, apply current-model results, and verify zero pending "
    "before reporting completion. Do not repeat init, start another model, or write "
    "in CI, preview, or read-only mode. Honor any explicit user limits."
)
MARKER = re.compile(r"(?m)^Agent continuation: [1-9][0-9]* (?:business entries )?pending[. ]")


def matches(command):
    # Parse only simple commands. Never interpret expansions or execute input.
    if not isinstance(command, str) or len(command) > 16384 or '<<' in command:
        return False
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=';&|\n')
        lexer.whitespace = ' \t\r'
        lexer.whitespace_split = True
        words = list(lexer)
    except ValueError:
        return False
    part = []
    for word in words + [';']:
        if word not in (';', '&&', '||', '|', '&', '\n'):
            part.append(word)
            continue
        args, part = part, []
        if not args or '--dry-run' in args or '--help' in args or '-h' in args:
            continue
        if args[0] in ('env', 'command'):
            args = args[1:]
        if not args or os.path.basename(args[0]) != 'invar':
            continue
        args = args[1:]
        if args and args[0] in ('-C', '--workdir'):
            args = args[2:]
        elif args and args[0].startswith(('--workdir=', '-C=')):
            args = args[1:]
        if args and args[0] == 'init':
            return True
    return False


def notification(event):
    if not isinstance(event, dict) or event.get('hook_event_name') != 'PostToolUse':
        return
    if event.get('tool_name') not in ('Bash','bash','shell','exec_command','run_shell_command'):
        return
    if event.get('permission_mode') == 'plan' or os.environ.get('CI') or os.environ.get('GITHUB_ACTIONS'):
        return
    args = event.get('tool_input')
    if not isinstance(args, dict) or not matches(args.get('command', args.get('cmd'))):
        return
    response = event.get('tool_response')
    if isinstance(response, dict):
        if response.get('exit_code', response.get('exitCode',0)) not in (0,'0') or response.get('interrupted') or response.get('is_error'):
            return
        response = response.get('stdout') or response.get('output')
    if not isinstance(response,str) or not MARKER.search(response):
        return
    return {'hookSpecificOutput': {'hookEventName':'PostToolUse','additionalContext':NOTICE}}


if __name__ == '__main__':
    try:
        result = notification(json.loads(sys.stdin.buffer.read(1024*1024)))
        if result:
            print(json.dumps(result))
    except (ValueError, RecursionError):
        pass
