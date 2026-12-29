"""Offline D1 contract, exercised by the existing intake suite."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / "skills/noraflow"
APPROVED = {"mode": "demo", "demo": {"level": "D1", "authorized": True, "isolated": True}}


class DemoReplay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.scratch = Path(tmp.name)
        self.project = self.scratch / "project"
        self.project.mkdir()
        (self.project / ".git").mkdir()
        (self.project / "source").write_text("original")

    def generate(self, data, destination=None, *, allowed=False):
        base = destination or self.scratch

        def snapshot():
            return {
                str(p): p.read_bytes() if p.is_file() else None
                for p in self.scratch.rglob("*")
            }

        before = snapshot()
        result = subprocess.run(
            [sys.executable, "-B", SKILL / "demo.py", "jump"],
            cwd=self.project, env=dict(os.environ, TMPDIR=str(base)),
            input=json.dumps(data), text=True, capture_output=True,
        )
        if not allowed:
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("D0", result.stderr)
            self.assertEqual(snapshot(), before)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        page = Path(result.stdout.strip())
        self.assertEqual(page.parent.parent, self.scratch)
        self.assertEqual(page.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(set(snapshot()) - set(before), {str(page), str(page.parent)})
        self.assertEqual((self.project / "source").read_text(), "original")
        return page.read_text()

    def test_demo_isolation(self):
        for facts in ({}, {"mode": "read"}, {"read_only": True}, {"plan_only": True},
                      {"prd_only": True}, {"mode": "explain"}):
            self.generate(dict(APPROVED, **facts) if facts else {})
        for override in ({"authorized": False}, {"authorized": "true"}, {"isolated": False},
                         {"level": "D2"}, {"real_resources": True}):
            self.generate(dict(APPROVED, demo=dict(APPROVED["demo"], **override)))
        alias = self.scratch / "alias"
        alias.symlink_to(self.project)
        for location in (alias, self.project, self.project / ".git", self.scratch / "missing"):
            self.generate(APPROVED, location)
        html = self.generate(dict(APPROVED, original="do-not-embed"), allowed=True)
        for marker in ("do-not-embed", "fetch(", "https://", "http://", "localStorage"):
            self.assertNotIn(marker, html)

    @unittest.skipUnless(shutil.which("node"), "Node required for offline timing replay")
    def test_jump_timing(self):
        html = self.generate(APPROVED, allowed=True)
        model = html.split('<script id="timing">')[1].split('</script>')[0]
        subprocess.run(["node", "-e", model + """
const assert = require('node:assert/strict');
for (const [kind, limit] of [['late', 100], ['early', 120]]) {
  for (const ms of [0, 80, 160, limit, limit+1]) {
    assert.equal(trial(kind, ms, limit), ms <= limit, kind+' '+ms);
    assert.equal(trial(kind, ms, 0), ms === 0);
  }
}
assert.equal(height(900, false, true, 80),78,'land on continuous ground');
assert.ok(height(900, true, false, 160)>78, 'fall after missing ledge');
for (let t=-400; t<=900; t+=5) {
  const bottom = height(t, false, true, 80);
  assert.ok(bottom >= 22 && bottom <= 78,'visible and above ground');
}
const active = jumper(100,120);
assert.equal(active.press(0), true);
active.leave(1);
assert.equal(active.press(80), false, 'cannot reuse grace after a jump');
const buffered = jumper(0,120);
buffered.leave(0);
assert.equal(buffered.press(80), false);
assert.equal(buffered.land(200), true);
assert.equal(buffered.land(201), false, 'one input, one jump');
"""], check=True, timeout=5)
