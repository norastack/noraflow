import importlib.util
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
            repo="goutils",
            measure="central cleanup",
            method="structure",
            replay={"task-1": "cancel test", "task-2": "shutdown test"},
            negative="bad rejected",
            positive="valid works",
            authorized=True,
        )
        self.assertEqual(report(a, b, fix=fix)["state"], "closed")
        for patch in (dict(replay={"task-1": "x"}), dict(method="prompt"), dict(positive="")):
            self.assertEqual(report(a, b, fix=dict(fix, **patch))["state"], "open")
        self.assertEqual(report(a, b, fix=dict(fix, authorized=False))["state"], "pending-approval")
        self.assertEqual(report(dict(a, severe=True))["state"], "open")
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
