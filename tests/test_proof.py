import importlib.util
import re
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "gate", Path(__file__).resolve().parents[1] / "skills/noraflow/gate.py"
)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def charge(protected):
    ledger = []
    for key in ("order-9", "order-9"):
        if not protected or key not in ledger:
            ledger.append(key)
    return ledger


class Proof(unittest.TestCase):
    def test_code_map_handoffs(self):
        root = Path(__file__).resolve().parents[1]
        guide = root / "skills/noraflow/references/code-map.md"
        for word in ("invar_code_semantics", "semantics apply", "semantics check", "invar_code_entries", "codemap graph", "--relation flow", "invar_code_map", "codemap update", "codemap check", "importedBy", "calls", "references", "implementations", "--direction", "--depth", "复用"):
            self.assertIn(word, guide.read_text())
        entries = [root / "skills" / ("noraflow" + stage) / "SKILL.md"
                   for stage in ("", "-start", "-prd", "-spec", "-build", "-debug", "-verify", "-ship")]
        for entry in entries + [guide.parent / name for name in ("research.md", "evidence.md")]:
            refs = re.findall(r"\]\(([^)]*code-map\.md)\)", entry.read_text())
            self.assertIn(guide, [(entry.parent / ref).resolve() for ref in refs], entry)

    def test_go_workflow_handoffs(self):
        root = Path(__file__).resolve().parents[1]
        guide = root / "skills/noraflow/references/go-development.md"
        self.assertTrue(guide.is_file())
        for stage in ("", "-start", "-prd", "-spec", "-build", "-debug", "-verify", "-ship"):
            entry = root / "skills" / ("noraflow" + stage) / "SKILL.md"
            with self.subTest(stage=entry.parent.name):
                links = re.findall(r"\]\(([^)]+go-development\.md)\)", entry.read_text())
                self.assertIn(guide, [(entry.parent / link).resolve() for link in links])
        for target in re.findall(r"\]\(([^)]+)\)", guide.read_text()):
            if "://" not in target:
                self.assertTrue((guide.parent / target.split("#")[0]).is_file(), target)

    def test_production_origin_and_version(self):
        row = dict(
            id="drag", revision="abc", version="v1.0", origin="production", kind="runtime",
            environment="isolated", input="release", command="check drag", proof="positions",
            expected="stop", actual="stop", status="pass",
        )
        data = dict(revision="abc", version="v1.0", required={"drag": "runtime"}, critical=[])
        for bad in [
            dict(origin="prototype"), dict(origin="knowledge"), dict(version="old"),
            dict(status="unsupported"), dict(status="not-run"),
        ]:
            self.assertFalse(gate.proof(dict(data, rows=[dict(row, **bad)]))["ready"])
        without_origin = row.copy()
        without_origin.pop("origin")
        self.assertFalse(gate.proof(dict(data, rows=[without_origin]))["ready"])
        self.assertTrue(gate.proof(dict(data, rows=[row]))["ready"])
        legacy = data.copy()
        legacy.pop("version")
        self.assertFalse(gate.proof(dict(legacy, rows=[dict(row, version="stale")]))["ready"])
        without_version = row.copy()
        without_version.pop("version")
        self.assertTrue(gate.proof(dict(legacy, rows=[without_version]))["ready"])

    def test_knowledge_review_never_promotes(self):
        item = dict(
            source="local test", hypothesis="preserve mapping", domain="knowledge",
            scope="release after drag", revision="abc", evidence="release trace",
        )
        for domain, owner in [
            ("knowledge", "Invar"), ("business", "product regression"), ("process", "noraflow"),
        ]:
            proposal = gate.candidate(dict(item, domain=domain))
            self.assertEqual(proposal, dict(state="candidate", owner_type=owner, next="propose"))
        self.assertEqual(gate.candidate(dict(item, authorized="true"))["next"], "propose")
        self.assertEqual(gate.candidate(dict(item, authorized=True, evidence=""))["next"], "propose")
        self.assertEqual(
            gate.candidate(dict(item, authorized=True)),
            dict(state="candidate", owner_type="Invar", next="review"),
        )

    def test_route_research_by_ownership(self):
        source = dict(source="SQL adapter", hypothesis="close after failed ping", scope="startup")
        for domain, binding, target in [
            ("framework", "go", "gobase"),
            ("framework", "kubernetes", "controlplane"),
            ("framework", "project", "project/internal"),
            ("wiring", "gobase", "gobase/invar"),
            ("wiring", "controlplane", "controlplane/invar"),
            ("wiring", "generic", "Invar/packs"),
            ("wiring", "project", "project/invar"),
            ("boundary", "project", "project/.invar"),
            ("boundary", "gobase", "gobase/.invar"),
            ("boundary", "controlplane", "controlplane/.invar"),
            ("boundary", "generic", "Invar"),
        ]:
            with self.subTest(domain=domain, binding=binding):
                item = dict(source, domain=domain, binding=binding, consumers=["app-A", "app-B"])
                result = gate.candidate(item)
                self.assertEqual(result.get("target"), target)
                self.assertEqual(result["owner_type"], gate.OWNERS[domain])
                self.assertEqual(result["next"], "propose")
                ready = dict(item, authorized=True, revision="abc", evidence="timeout test")
                self.assertEqual(gate.candidate(ready)["next"], "review")
                for patch in (dict(authorized="true"), dict(evidence=" "), dict(revision="")):
                    self.assertEqual(gate.candidate(dict(ready, **patch))["next"], "propose")

    def test_go_reuse_requires_distinct_uses_or_verified_value(self):
        item = dict(
            domain="framework", binding="go", source="SQL adapter", hypothesis="safe cleanup",
            scope="startup", authorized=True, revision="abc", evidence="timeout test",
        )
        for consumers in [[], ["svc"], ["svc", " SVC "]]:
            proposal = gate.candidate(dict(item, consumers=consumers))
            self.assertEqual(proposal.get("target"), "project/internal")
            self.assertEqual(proposal["next"], "propose")
        single = dict(item, consumers=["svc"], reuse_evidence="independent driver matrix")
        self.assertEqual(gate.candidate(single)["target"], "gobase")
        self.assertEqual(gate.candidate(single)["next"], "review")
        self.assertEqual(gate.candidate(dict(single, reuse_evidence=True))["next"], "propose")

    def test_research_never_guesses_a_provider(self):
        item = dict(source="local", hypothesis="cleanup", scope="startup", domain="wiring")
        for domain in ("framework", "wiring", "boundary"):
            unbound = gate.candidate(dict(item, domain=domain, authorized=True, revision="a", evidence="t"))
            self.assertEqual(unbound.get("next"), "propose")
            self.assertNotIn("target", unbound)
        for invalid in [
            None, [], {}, dict(item, source=" "), dict(item, domain="manual"),
            dict(item, domain=["knowledge"]), dict(item, binding=["project"]),
            dict(item, binding="goutils"), dict(item, binding="unlisted"),
            dict(item, domain="framework", binding="go", consumers="AB"),
            dict(item, domain="framework", binding="go", consumers=["a", " "]),
            dict(item, domain="boundary", binding="go"),
            dict(item, domain="knowledge", binding="gobase", authorized=True, revision="a", evidence="t"),
        ]:
            self.assertEqual(gate.candidate(invalid), dict(state="unattributed"))

    def test_counterexample(self):
        def assertion(enabled):
            self.assertEqual(len(charge(enabled)), 1, "duplicate debit")

        with self.assertRaisesRegex(AssertionError, "duplicate debit"):
            assertion(False)
        assertion(True)
        row = dict(
            id="pay",
            revision="abc",
            environment="sandbox",
            input="retry order-9",
            expected="one debit",
            actual="one debit",
            command="test_counterexample",
            proof="ledger",
            kind="runtime",
            status="pass",
        )
        data = dict(revision="abc", required={"pay": "runtime"}, critical=["pay"], rows=[row])
        self.assertFalse(gate.proof(data)["ready"])
        row["control"] = dict(
            signal="duplicate debit",
            observed="duplicate debit",
            failed=True,
            restored=True,
            proof="isolated ledger assertion",
        )
        self.assertTrue(gate.proof(data)["ready"])
        for bad in (dict(observed="compile error"), dict(failed=False), dict(restored=False)):
            self.assertFalse(
                gate.proof(dict(data, rows=[dict(row, control=dict(row["control"], **bad))]))["ready"]
            )
        for bad in (dict(kind="static"), dict(kind="preview"), dict(revision="old"), dict(actual="")):
            self.assertFalse(gate.proof(dict(data, rows=[dict(row, **bad)]))["ready"])
        na = dict(id="unused", status="n/a", reason="not enabled")
        self.assertTrue(gate.proof(dict(data, rows=[row, na]))["ready"])
        self.assertFalse(gate.proof(dict(data, rows=[row, dict(na, reason="")]))["ready"])
        data["required"].update(ui="manual", user="runtime", net="runtime")
        data["rows"] += [
            dict(row, id="ui", kind="manual"),
            dict(id="user", status="fail"),
            dict(id="net", status="not-run", reason="offline"),
        ]
        self.assertEqual(set(gate.proof(data)["blocked"]), {"ui", "user", "net"})
        self.assertFalse(gate.proof(dict(data, rows=[]))["ready"])

    def test_independent_incidents(self):
        a = dict(
            event="task-1",
            rule="cleanup",
            condition="cancel",
            gap="no owner",
            domain="framework",
            evidence="task-1/log",
        )
        b = dict(a, event="task-2", evidence="task-2/log")
        different = dict(b, gap="wrong timeout")

        def report(*events, **extra):
            return gate.incidents(dict(events=list(events), **extra))

        self.assertEqual(report(a, a, a, different)["count"], 1)
        self.assertEqual(report(a, dict(a, event="retry"))["count"], 1)
        # A re-import may give the same log a new ID, then attach a new log
        # to that ID. Neither operation creates an independent incident.
        alias = dict(a, event=b["event"])
        for sequence in [(a, alias, b), (a, b, alias)]:
            self.assertEqual(report(*sequence)["events"], ["task-1"])
            self.assertEqual(report(*sequence)["state"], "regression")
        self.assertEqual(report()["state"], "unattributed")
        self.assertEqual(report(a, b)["state"], "open")
        self.assertEqual(report(a, b)["owner_type"], "shared framework")
        fix = dict(
            owner="team",
            repo="gobase",
            measure="central cleanup",
            method="structure",
            replay={"task-1": "cancel test", "task-2": "shutdown test"},
            negative="bad rejected",
            positive="valid works",
            authorized=True,
        )
        self.assertEqual(report(a, b, fix=fix)["state"], "closed")
        manual = dict(fix, method="workflow")
        self.assertEqual(report(a, b, fix=manual)["state"], "open")
        self.assertEqual(report(a, dict(b, domain="manual"), fix=fix)["state"], "open")
        manual["automation_limits"] = "subjective feel requires human review"
        self.assertEqual(report(a, b, fix=manual)["state"], "closed")
        for patch in (dict(replay={"task-1": "x"}), dict(method="prompt"), dict(positive="")):
            self.assertEqual(report(a, b, fix=dict(fix, **patch))["state"], "open")
        self.assertEqual(report(a, b, fix=dict(fix, authorized=False))["state"], "pending-approval")
        self.assertEqual(report(dict(a, severe=True))["state"], "open")
        for flag in ("severe", "missed"):
            for missing in ("event", "evidence"):
                with self.subTest(flag=flag, missing=missing):
                    incomplete = dict(a, **{flag: True, missing: ""})
                    self.assertEqual(report(incomplete, b)["state"], "unattributed")
        self.assertEqual(report(dict(a, severe="true"))["state"], "unattributed")
        self.assertEqual(report(dict(a, missed=1))["state"], "unattributed")
        self.assertEqual(report(dict(a, gap=""))["state"], "unattributed")
        for domain, owner in [
            ("process", "noraflow"),
            ("business", "product regression"),
            ("boundary", "Invar policy"),
            ("wiring", "PatternPack"),
        ]:
            self.assertEqual(report(dict(a, domain=domain))["owner_type"], owner)
        self.assertEqual(report(a, dict(b, missed=True), fix=fix)["state"], "open")
        self.assertEqual(
            report(a, dict(b, missed=True), fix=dict(fix, miss_cause="wrong matcher"))["state"],
            "closed",
        )
