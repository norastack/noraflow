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
