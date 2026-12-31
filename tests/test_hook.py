import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Staged(unittest.TestCase):
    def test_partial_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def run(*args):
                return subprocess.run(args, cwd=root, capture_output=True, text=True)

            run("git", "init", "-q").check_returncode()
            hook = ROOT / "templates/githooks/pre-commit"
            f = root / "some file.sh"
            (root / "unrelated.sh").write_text("if\n")
            valid = "#!/usr/bin/env bash\necho hello\n"
            f.write_text(valid)
            run("git", "add", f).check_returncode()
            f.write_text("if\n")
            p = run(hook)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("index checks:", p.stderr)
            self.assertEqual(f.read_text(), "if\n")
            run("git", "add", f).check_returncode()
            f.write_text(valid)
            p = run(hook)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("some file.sh", p.stderr)
            self.assertEqual(f.read_text(), valid)
            self.assertEqual(run("git", "show", ":some file.sh").stdout, "if\n")
            run("git", "add", f).check_returncode()
            (root / "bad.go").write_text("package p\nvar x=1\n")
            run("git", "add", "bad.go").check_returncode()
            p = run(hook)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("gofmt", p.stderr)

    def test_go_source_must_be_a_complete_file(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            go_file = repo / "lib.go"
            # gofmt on stdin accepts this fragment. A .go file must declare a package.
            go_file.write_text("hello\n")
            subprocess.run(["git", "add", "lib.go"], cwd=repo, check=True)
            go_file.write_text("package lib\n")
            p = subprocess.run(
                [ROOT / "templates/githooks/pre-commit"], cwd=repo, capture_output=True, text=True
            )
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("lib.go", p.stderr)
            self.assertEqual(go_file.read_text(), "package lib\n")

    def test_init_respects_custom_hook_directory(self):
        import os

        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            repo = home / "demo"
            subprocess.run(["git", "init", "-q", repo], check=True)
            subprocess.run(["git", "config", "core.hooksPath", "custom"], cwd=repo, check=True)
            (repo / "openspec").mkdir()
            (repo / "custom").mkdir()
            custom = repo / "custom/pre-commit"
            custom.write_text("# existing hook")
            tool = home / "openspec"
            tool.write_text("#!/bin/sh\nexit 1\n")
            tool.chmod(0o755)
            env = dict(os.environ, HOME=str(home), PATH=str(home) + os.pathsep + os.environ["PATH"])
            p = subprocess.run(
                ["bash", ROOT / "scripts/init-project.sh", repo],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("core.hooksPath", p.stdout)
            self.assertEqual(custom.read_text(), "# existing hook")
            self.assertFalse((repo / ".git/hooks/pre-commit").exists())
            self.assertFalse((repo / ".git/hooks/pre-push").exists())

    def test_code_map_bootstrap_and_existing_worktree(self):
        import os

        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            repo = home / "old project"
            (repo / "openspec").mkdir(parents=True)
            (home / "openspec").write_text("#!/bin/sh\nexit 1\n")
            (home / "openspec").chmod(0o755)
            (home / "invar").write_text('#!/bin/sh\nprintf "%s|%s\\n" "$PWD" "$*" >> "$HOME/steps"\n')
            (home / "invar").chmod(0o755)
            env = dict(os.environ, HOME=str(home), PATH=str(home) + os.pathsep + os.environ["PATH"])
            cmd = ["bash", ROOT / "scripts/init-project.sh", repo, "--with-invar"]
            subprocess.run(cmd + ["--dry-run"], check=True, capture_output=True, env=env)
            self.assertFalse((home / "steps").exists())
            subprocess.run(cmd, check=True, capture_output=True, env=env)
            self.assertIn(f"{repo}|init --preset hexagonal-go", (home / "steps").read_text())
            (home / "steps").write_text("")
            (repo / ".invar").mkdir()
            config = repo / ".invar/config.yaml"
            config.write_text("existing")
            subprocess.run(cmd, check=True, capture_output=True, env=env)
            steps = (home / "steps").read_text()
            self.assertIn(f"{repo}|codemap update", steps)
            self.assertNotIn("|init --preset", steps)
            self.assertIn("|ide init", steps)
            self.assertEqual(config.read_text(), "existing")
            (repo / ".invar/codemap").mkdir()
            (repo / ".invar/codemap/index.json").write_text("preserve")
            (home / "steps").write_text("")
            subprocess.run(cmd, check=True, capture_output=True, env=env)
            self.assertNotIn("codemap", (home / "steps").read_text())

    def test_map_finalization_is_gated_and_ci_is_read_only(self):
        import os

        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            subprocess.run(["git", "init", "-q", repo], check=True)
            (repo / ".invar").mkdir()
            (repo / ".invar/config.yaml").touch()
            (repo / "invar").write_text('#!/bin/sh\necho "$*" >> steps\n')
            (repo / "invar").chmod(0o755)
            env = dict(os.environ, CI="", GITHUB_ACTIONS="", PATH=folder + ":" + os.environ["PATH"])

            def run(*args, ci=False):
                return subprocess.run([ROOT / "scripts/finish-code-map.sh", *args], cwd=repo,
                                      capture_output=True, env=dict(env, CI="true" if ci else ""))

            steps = repo / "steps"
            self.assertNotEqual(run("--", "false").returncode, 0)
            self.assertNotEqual(run("--", "true", ci=True).returncode, 0)
            self.assertFalse(steps.exists())
            run("--", "true").check_returncode()
            self.assertEqual(steps.read_text().splitlines(), ["codemap update", "codemap check", "codemap graph --format entries", "codemap semantics check"])
            self.assertNotEqual(run("--check", ci=True).returncode, 0)
            for name in (".invar/codemap/index.json", ".invar/codemap/symbols.json",
                         ".invar/codemap/dependencies.json", ".invar/codemap/calls.json",
                         ".invar/codemap/references.json", ".invar/codemap/implementations.json",
                         "docs/codemap/index.html"):
                path = repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
                subprocess.run(["git", "add", name], cwd=repo, check=True)
            run("--check", ci=True).check_returncode()
            for graph in ("calls", "references", "implementations"):
                rel = f".invar/codemap/{graph}.json"
                subprocess.run(["git", "rm", "--cached", "-q", rel], cwd=repo, check=True)
                self.assertNotEqual(run("--check", ci=True).returncode, 0)
                subprocess.run(["git", "add", rel], cwd=repo, check=True)
            views = repo / "docs/codemap/views.json"
            views.write_text("[]")
            self.assertNotEqual(run("--check", ci=True).returncode, 0)
            subprocess.run(["git", "add", views], cwd=repo, check=True)
            run("--check", ci=True).check_returncode()
            scope = repo / "docs/codemap/scope.json"
            scope.write_text('["cmd/app"]')
            self.assertNotEqual(run("--check", ci=True).returncode, 0)
            subprocess.run(["git", "add", scope], cwd=repo, check=True)
            run("--check", ci=True).check_returncode()
            scope.unlink()
            self.assertNotEqual(run("--check", ci=True).returncode, 0)
            scope.write_text('["cmd/app"]')
            explanations = repo / "docs/codemap/semantics.json"
            explanations.write_text("{}")
            self.assertNotEqual(run("--check", ci=True).returncode, 0)
            subprocess.run(["git", "add", explanations], cwd=repo, check=True)
            run("--check", ci=True).check_returncode()
            (repo / "invar").write_text('#!/bin/sh\necho "$*" >> steps\nif [ "$*" = "codemap semantics check" ]; then exit 1; fi\n')
            self.assertEqual(run("--resume").returncode, 3)
            self.assertIn("codemap semantics plan --limit 12", steps.read_text())
            self.assertEqual(run("--check", ci=True).returncode, 1)
            (repo / "invar").write_text('#!/bin/sh\necho "$*" >> steps\n')
            path.write_text("unstaged")
            self.assertNotEqual(run("--check", ci=True).returncode, 0)
            self.assertEqual(steps.read_text().count("codemap update"), 1)


class InvarOnboarding(unittest.TestCase):
    def setUp(self):
        import os
        self.tmp = tempfile.TemporaryDirectory(prefix='nr handoff ')
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.env = dict(os.environ, HOME=str(self.home), CI='', GITHUB_ACTIONS='')
        for name in ('CODEX_HOME','CLAUDE_CONFIG_DIR'):
            self.env.pop(name, None)
        self.script = ROOT / 'scripts/install-links.sh'
        self.claude = self.home / '.claude/settings.json'
        self.claude.parent.mkdir()
        (self.home/'.codex-desktop').mkdir()
        self.base = '{"permissions":{"allow":[]},"hooks":{"PostToolUse":[{"matcher":"Read","hooks":[]}]}}'
        self.claude.write_text(self.base)
        self.guide = self.home / '.claude/CLAUDE.md'
        self.guide.write_text('Personal rules\n')

    def manage(self,*args):
        return subprocess.run([self.script,'--invar-init-only','--with-hooks',*args],
                              text=True,capture_output=True,env=self.env)

    def test_global_install_roundtrip(self):
        import json
        self.manage('--dry-run').check_returncode()
        self.assertFalse((self.home/'.agents').exists())
        self.assertNotEqual(self.manage('--status').returncode,0)
        self.manage().check_returncode()
        self.manage('--status').check_returncode()
        after = self.claude.read_bytes()
        self.manage().check_returncode()
        self.assertEqual(after,self.claude.read_bytes())
        self.assertEqual(len(json.loads(after)['hooks']['PostToolUse']),2)
        for folder in ('.agents','.claude'):
            self.assertEqual((self.home/folder/'skills/invar-init').resolve(),ROOT/'integrations/invar-init')
        self.manage('--uninstall').check_returncode()
        self.assertEqual(json.loads(self.base),json.loads(self.claude.read_text()))
        self.assertEqual(self.guide.read_text(),'Personal rules\n')
        self.assertFalse((self.home/'.agents/skills/invar-init').is_symlink())

    def test_conflicts_are_non_destructive(self):
        custom=self.home/'.claude/skills/invar-init'
        custom.mkdir(parents=True)
        self.assertNotEqual(self.manage().returncode,0)
        self.assertFalse((self.home/'.agents').exists())
        self.assertEqual(self.claude.read_text(),self.base)
        custom.rmdir()
        self.claude.write_text('not valid JSON')
        self.assertNotEqual(self.manage().returncode,0)
        self.assertFalse((self.home/'.agents').exists())

    def test_posttool_notification(self):
        import json
        import shlex
        self.manage().check_returncode()
        for cfg in (self.claude,self.home/'.codex/hooks.json',self.home/'.codex-desktop/hooks.json'):
            command=next(h['command'] for e in json.loads(cfg.read_text())['hooks']['PostToolUse']
                         for h in e['hooks'] if 'invar-init/scripts/notify.py' in h['command'])

            def send(cmd,output,mode='default',**env):
                payload={'hook_event_name':'PostToolUse','permission_mode':mode,'tool_name':'Bash',
                         'tool_input':{'command':cmd},'tool_response':output}
                r=subprocess.run(shlex.split(command),env=dict(self.env,**env),input=json.dumps(payload),
                                 capture_output=True,text=True,check=True)
                return r.stdout

            msg="Agent continuation: 2 business entries pending. private fixture"
            for cmd,out in [('invar init',dict(stdout=msg)),('cd app && invar init --preset minimal',msg),
                            ('invar -C "my app" init',dict(output=msg,exit_code=0))]:
                answer=send(cmd,out)
                self.assertIn('invar-init',json.loads(answer)['hookSpecificOutput']['additionalContext'])
                self.assertNotIn('private fixture',answer)
            for cmd in ('echo invar init','cat <<EOF\ninvar init\nEOF','invar init --dry-run','invar codemap check','invar init -h'):
                self.assertEqual(send(cmd,msg),'')
            self.assertEqual(send('invar init',msg,CI='true'),'')
            self.assertEqual(send('invar init',msg,mode='plan'),'')
            self.assertEqual(send('invar init',dict(stdout=msg,exit_code=1)),'')
            self.assertEqual(send('invar init','no pending tasks'),'')
