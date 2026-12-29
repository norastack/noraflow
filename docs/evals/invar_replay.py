"""Optional joint acceptance replay. Run under one go-tool-guarded slot.

Pass an absolute path to the locally built Invar binary. Requires Go, Git and
Python 3.11+. The regular intake suite has no dependency on an Invar checkout.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class InvarReplay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, INVAR_HOME=str(self.root / "home"), INVAR_WORK="off",
                        GOWORK="off", GOPROXY="off", GIT_CONFIG_GLOBAL=os.devnull)
        self.invoke("git", "init", "-q")
        self.write("go.mod", "module example.org/demo\n\ngo 1.24\n")
        self.write(".invar/config.yaml", """apiVersion: invar.dev/v1alpha1
kind: Config
spec:
  drivers: [{language: go, include: ["./..."]}]
  profiles:
    fast: {phase: completion, analyzers: ["arch.*", "go.*"]}
""")
        self.write(".invar/architecture.yaml", """apiVersion: invar.dev/v1alpha1
kind: ArchitectureMap
spec:
  globalInvariants:
    compositionRoots: ["cmd/app"]
    requireFullUnitOwnership: true
  components:
    - name: store
      root: internal/store
      composedBy: ["cmd/app"]
      pattern: hexagonal
      rings:
        adapters:
          paths: ["internal/store/adapter/*"]
          isolateSiblings: true
          requireReachableFromComposedBy: true
""")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text)

    def invoke(self, *args, code=0, stdin=""):
        result = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True,
                                text=True, input=stdin, timeout=40)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def cli(self, *args, **kwargs):
        return self.invoke(binary, "-C", self.root, *args, **kwargs)

    def test_frontend_lookup(self):
        self.assertIn("release-demo", self.cli("convention", "overview"))
        name = "common/release-motion"
        card = json.loads(self.cli("convention", name, "-o", "json"))
        books = {p["id"]: p["asset"] for p in card["spec"]["playbooks"]}
        demo = books["release-demo"]
        self.assertEqual(demo["reference"], dict(id="release-model",
                                               version=books["release-model"]["version"]))
        self.assertEqual(demo["evidence"]["version"], demo["version"])
        self.assertEqual(demo["language"], "javascript")
        self.assertIn("release-model", self.cli("convention", name, "-p", "release-model"))
        text = self.cli("convention", name, "-p", "release-demo")
        for marker in ("static=unsupported", "runtime=not-run", "release-motion.test.js"):
            self.assertIn(marker, text)
        rpc = [
            dict(id=1, method="initialize", params={}),
            dict(method="notifications/initialized"),
            dict(id=2, method="tools/call", params=dict(name="invar_convention", arguments=dict(
                workdir=str(self.root), topic=name, playbook="release-demo"))),
        ]
        raw = "".join(json.dumps(dict(jsonrpc="2.0", **r)) + "\n" for r in rpc)
        reply = [json.loads(s) for s in self.cli("mcp", stdin=raw).splitlines() if s.startswith("{")]
        match = next(r["result"] for r in reply if r.get("id") == 2)
        self.assertFalse(match.get("isError"))
        self.assertIn("release-demo@"+demo["version"], match["content"][0]["text"])
        self.assertFalse((self.root / "home").exists())
        print("UI-1 v1.0 browser", name, demo["reference"], demo["evidence"]["bodySHA256"])

    def test_second_adapter(self):
        self.assertIn("hexagonal/adapter", self.cli("pack", "explain", "hexagonal/adapter"))
        check = ("check", "--profile", "fast", "--scope", "full")

        def generate(provider):
            self.cli("new", "hexagonal/adapter", "-p", "component=store", "-p",
                     "provider="+provider, "-p", "modulePath=example.org/demo")

        def wire(*providers):
            imports = "".join(f'import "example.org/demo/internal/store/adapter/{p}"\n'
                              for p in providers)
            entries = "".join(f'{p}.Kind: func() string {{ a,_ := {p}.New({p}.Config{{}}); '
                              f'return a.Describe().Kind }},\n' for p in providers)
            self.write("cmd/app/main.go", "package main\n"+imports+
                       "var registry = map[string]func() string{\n"+entries+"}\nfunc main() {}\n")

        generate("local")
        wire("local")
        self.cli(*check)
        generate("remote")
        self.assertIn("INV-ARCH-ORPHAN", self.cli(*check, code=1))
        wire("local", "remote")
        self.cli(*check)
        path = self.root / "internal/store/adapter/remote/cross.go"
        path.write_text('package remote\nimport "example.org/demo/internal/store/adapter/local"\n'
                        'const fallback = local.Kind\n')
        self.assertIn("INV-ARCH-HEX", self.cli(*check, code=1))
        path.unlink()
        self.cli(*check)
        self.write("cmd/app/main_test.go", """package main
import "testing"
func TestRegistry(t *testing.T) {
    for _, key := range []string{"local","remote"} {
        if registry[key] == nil || registry[key]() != key { t.Fatal(key) }
    }
}
""")
        print(self.invoke("go", "test", "-p=1", "-count=1", "./..."))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    binary = parser.parse_args().binary.resolve(strict=True)
    unittest.main(argv=[__file__], verbosity=2)
