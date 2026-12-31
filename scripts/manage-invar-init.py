#!/usr/bin/env python3
"""Manage only NoraFlow's global invar-init links, instruction blocks and opt-in hooks."""
import argparse
import json
import os
from pathlib import Path
import shlex
import stat
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1] / 'integrations/invar-init'
BEGIN = '<!-- noraflow:invar-init begin -->'
END = '<!-- noraflow:invar-init end -->'


def instruction(client):
    folder = '~/.agents' if client == 'codex' else '${CLAUDE_CONFIG_DIR:-$HOME/.claude}'
    return (BEGIN + '\n'
            'When the user asks to initialize a project with Invar (including just `invar init` '
            'or NoraFlow `--with-invar`), automatically follow the personal `invar-init` skill '
            f'(`{folder}/skills/invar-init/SKILL.md`) in this session. After successful initialization, '
            'finish the pending business summaries using this model and verify `invar codemap semantics check` '
            'before reporting completion. Do not wait for another prompt, repeat initialization, or launch '
            'another model. Honor user exclusions, CI, dry runs, read-only mode, failures and empty projects.\n'
            + END)


def update_instructions(raw, client, remove):
    block = instruction(client)
    if BEGIN in raw or END in raw:
        if raw.count(BEGIN) != 1 or raw.count(END) != 1 or block not in raw:
            raise ValueError('Custom or incomplete invar-init block, refusing to replace it')
        return raw.replace(block + '\n', '').replace(block, '') if remove else raw
    if remove:
        return raw
    return raw + ('' if not raw or raw.endswith('\n') else '\n') + block + '\n'


def hook(client, folder):
    name = 'Bash' if client == 'claude' else '^(Bash|bash|shell|exec_command|run_shell_command)$'
    script = folder/'skills/invar-init/scripts/notify.py'
    cmd = shlex.join([sys.executable, '-I', '-B', str(script)])
    return {'matcher':name, 'hooks':[{'type':'command', 'command':cmd, 'timeout':5}]}


def update_hooks(raw, spec, remove, event="PostToolUse"):
    config = json.loads(raw) if raw else {}
    if not isinstance(config, dict) or not isinstance(config.get('hooks', {}), dict):
        raise ValueError('Expected a JSON object with a hooks object')
    events = config.get('hooks', {}).get(event, [])
    if not isinstance(events, list):
        raise ValueError('Expected PostToolUse array')
    if (spec in events) != remove:
        return raw
    if remove:
        events.remove(spec)
    else:
        events.append(spec)
    if events:
        config.setdefault('hooks', {})[event] = events
    else:
        config['hooks'].pop('PostToolUse', None)
        if not config['hooks']:
            config.pop('hooks')
    return json.dumps(config, ensure_ascii=False, indent=2) + '\n'


def targets(home, target):
    if target in ('all','codex'):
        codex = Path(os.environ.get('CODEX_HOME') or home/'.codex')
        clients = [home/'.codex', home/'.codex-desktop', codex]
        for folder in dict.fromkeys(clients):
            if folder == codex or folder.is_dir():
                yield 'codex',home/'.agents',folder/'AGENTS.md',folder/'hooks.json'
    if target in ('all','claude'):
        folder = Path(os.environ.get('CLAUDE_CONFIG_DIR') or home/'.claude')
        yield 'claude',folder,folder/'CLAUDE.md',folder/'settings.json'


def atomic(path, data, mode):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        try:
            os.fchmod(f.fileno(), mode)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name,path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def run(args):
    home = Path.home()
    remove = args.mode == 'uninstall'
    links, files = {}, {}
    if not (SOURCE/"scripts/edit.py").is_file() or not (SOURCE/'SKILL.md').is_file() or not (SOURCE/'scripts/notify.py').is_file():
        raise ValueError('Missing invar-init skill files')
    for client,folder,guide,settings in targets(home,args.target):
        if not guide.is_absolute() or not folder.is_absolute():
            raise ValueError('Client configuration directory must be absolute')
        dest = folder/'skills/invar-init'
        if dest.exists() or dest.is_symlink():
            if not dest.is_symlink() or dest.resolve() != SOURCE:
                raise ValueError(f'Unmanaged skill preserved at {dest}')
        if dest.is_symlink() == remove:
            links[dest] = SOURCE
        for path in ([guide,settings] if args.with_hooks else [guide]):
            if path.is_symlink() or (path.exists() and not path.is_file()):
                raise ValueError(f'Unmanaged settings path {path}')
            before = path.read_bytes() if path.exists() else None
            raw = (before or b'').decode('utf-8')
            if path == guide:
                after = update_instructions(raw,client,remove)
            else:
                after = update_hooks(raw,hook(client,folder),remove)
                if client=="codex":
                    edit = folder/'skills/invar-init/scripts/edit.py'
                    command = shlex.join([sys.executable, '-I', '-B', str(edit)])
                    item = {'matcher':'^(apply_patch|Write|Edit|MultiEdit)$',
                            'hooks':[{'type':'command','command':command,'timeout':60}]}
                    for event in ('PreToolUse','PostToolUse'):
                        after = update_hooks(after,item,remove,event)
            if after != raw:
                files[path] = before, after.encode('utf-8')
    for path in [*links,*files]:
        print('  [CHANGE]',path)
    if not links and not files:
        print('  [OK] invar-init', args.target, 'with hooks' if args.with_hooks else 'skill and guidance')
        return 0
    if args.mode == 'status' or args.dry_run:
        return 1 if args.mode=='status' else 0
    backup = home/'.local/state/noraflow/invar-init'
    backup.mkdir(mode=0o700,parents=True,exist_ok=True)
    location=Path(tempfile.mkdtemp(prefix='before-',dir=backup))
    print('  [BACKUP]',location)
    for i,(path,(before,_)) in enumerate(files.items()):
        if before is not None:
            atomic(location/f'{i}-{path.name}',before,0o600)
    atomic(location/'paths.json',json.dumps([str(p) for p in files]).encode(),0o600)
    if not remove:
        for dest,src in links.items():
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.symlink_to(src,target_is_directory=True)
    for path,(before,after) in files.items():
        if (path.read_bytes() if path.exists() else None) != before:
            raise ValueError(f'Concurrent edit detected at {path}')
        mode = stat.S_IMODE(path.stat().st_mode) if before is not None else 0o600
        atomic(path,after,mode)
    if remove:
        for dest in links:
            if dest.is_symlink() and dest.resolve()==SOURCE:
                dest.unlink()
    return 0


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--target',choices=['all','codex','claude'],default='all')
    parser.add_argument('--mode',choices=['status','install','uninstall'],default='install')
    parser.add_argument('--with-hooks',action='store_true')
    parser.add_argument('--dry-run',action='store_true')
    try:
        sys.exit(run(parser.parse_args()))
    except (ValueError,OSError) as err:
        print(f'invar-init: {err}',file=sys.stderr)
        sys.exit(2)
