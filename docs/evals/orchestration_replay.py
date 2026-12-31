"""Exercise the installed JSON interface and trusted delivery gate on the same facts."""
import copy
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

from tests import test_delivery as fixtures
from tests.test_intake import READY, DECISION, SCOPE

ROOT = Path(__file__).resolve().parents[2]
FLOW = ROOT / "skills/noraflow/workflow.py"
GATE = runpy.run_path(str(FLOW.with_name("gate.py")))
VALIDATE = runpy.run_path(str(ROOT / "scripts/verify-delivery.py"))["validate"]


def delegated():
    data = fixtures.DeliveryEvidence.receipt()
    for key in DECISION:
        data.pop(key)
    data["acceptance"]["delegation"] = dict(scope="ordinary-engineering", granted_by="user choice #3")
    data["technical_decision"] = dict(project="repo", change_id="change", version="v1",
                                      source="delegated", validation="passed", digest="sha256:" + "1"*64)
    return data


class Delegation(unittest.TestCase):
    def test_delivery_and_entry(self):
        r = delegated()
        self.assertEqual(GATE["route"](r)["next"], "build")
        self.assertEqual(VALIDATE(r, "repo", "tree"), "change")
        for field, patch in [
            ("acceptance", {"delegation": None}), ("acceptance", {"authorization": "plan"}),
            ("technical_decision", {"project": "another"}), ("technical_decision", {"change_id": "other"}),
            ("technical_decision", {"version": "old"}), ("technical_decision", {"validation": "failed"}),
            ("technical_decision", {"digest": ""}), ("technical_decision", {"source": "auto"}),
        ]:
            bad = copy.deepcopy(r)
            bad[field].update(patch)
            self.assertNotEqual(GATE["route"](bad)["next"], "build")
            with self.assertRaises(ValueError):
                VALIDATE(bad, "repo", "tree")
        with self.assertRaises(ValueError):
            VALIDATE(r, "repo", "tree", True)
        self.assertEqual(GATE["route"](dict(r, risk_level="L3"))["next"], "approve-scope")
        self.assertEqual(GATE["route"](dict(r, risk_level="L3", scope_approval="ok",
            scope_approval_project="repo", scope_approval_change_id="change", scope_approval_version="v1",
            rollback_approval="ok"))["next"], "approve-design")
        self.assertEqual(GATE["route"](dict(r, impacts=["auth"]))["next"], "blocked")
        self.assertEqual(GATE["route"](dict(r, spec_approved=True))["next"], "approve-design")


def invoke(facts, *flags):
    result = subprocess.run([sys.executable, "-B", FLOW, *flags], env=dict(os.environ,NORAFLOW_METRICS="off"), input=json.dumps(facts),
                            text=True, capture_output=True)
    if result.returncode not in (0, 1) or not result.stdout:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


class Workflow(unittest.TestCase):
    def test_task_scope(self):
        task = {"playbook": "feature", "execution_mode": "autonomous"}
        self.assertEqual(invoke(task, "--auto")["execution_mode"], "autonomous")
        self.assertEqual(invoke(task)["execution_mode"], "guided")
        for book in ("review", "research", "investigation", "retrospective"):
            self.assertEqual(invoke(dict(READY, playbook=book, goal="merged"), "--auto")["next"], "read")
        for goal, expected in [("answer", "read"), ("plan", "plan"), ("prd", "prd")]:
            self.assertEqual(invoke(dict(READY, playbook="feature", goal=goal), "--auto")["next"], expected)
        self.assertEqual(invoke(dict(READY, playbook="feature", tier="L3"), "--auto")["next"], "approve-scope")
        self.assertEqual(invoke(dict(READY, **SCOPE, playbook="feature", tier="L3"), "--auto")["next"], "approve-design")
        self.assertEqual(invoke(dict(READY, playbook="bug-fix"))["next"], "diagnose")
        self.assertEqual(invoke(dict(READY, playbook="feature", changed=True))["next"], "align")
        self.assertEqual(invoke(dict(READY, playbook="feature", stage="archived"))["next"], "blocked")
        self.assertEqual(invoke(dict(READY, playbook="unavailable"))["next"], "blocked")

    def test_goals_and_guides(self):
        flow = runpy.run_path(str(FLOW))
        for book in flow["DEFAULTS"]:
            step = flow["plan"]({"playbook": book})
            self.assertTrue((FLOW.parent / step["guide"]).is_file())
        for book in ("bug-fix", "performance", "incident"):
            self.assertEqual(invoke(dict(READY, playbook=book, goal="verified"))["next"], "diagnose")
        for flag, target in (("read_only", "read"), ("plan_only", "plan"), ("prd_only", "prd")):
            self.assertEqual(invoke(dict(READY, playbook="feature", goal="merged", **{flag:True}),
                                    "--auto")["next"], target)
        self.assertEqual(invoke(dict(playbook="prototype"))["next"], "read")
        self.assertEqual(invoke(dict(playbook="feature", tier="L1", mechanical=dict(
            exact=True, unique=True, invariant=True, no_choice=True)))["next"], "mechanical")

    def test_l1_repair_and_permissions(self):
        r = dict(fixtures.DeliveryEvidence.receipt(), risk_level="L1", playbook="feature",
                 goal="merged", revision="tree", review_passed=True, implementation_complete=True)
        self.assertEqual(invoke(dict(r, repair_needed=True))["next"], "reassess")
        self.assertEqual(invoke(dict(r, repair_needed=True, repair_in_scope=True))["next"], "debug")
        self.assertEqual(invoke(dict(r, revision="new"))["next"], "verify")
        for action, flag in [("push","pushed"), ("open_pr","pr_open"), ("merge","merged")]:
            resp = invoke(r, "--auto")
            self.assertEqual((resp["next"],resp["action"]), ("request-permission",action))
            r.setdefault("permissions", {})[action] = True
            if action == "merge":
                self.assertEqual(invoke(r)["next"], "check-pr")
                r["merge_checks_passed"] = True
            self.assertEqual(invoke(r)["next"], action)
            r[flag] = True
        self.assertEqual(invoke(r)["next"], "done")


class Recovery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.git("init", "-q", "-b", "feature")
        self.folder = self.repo / "openspec/changes/change"
        (self.folder / "specs/unit").mkdir(parents=True)
        (self.folder / "proposal.md").write_text("## Why\n\nSample\n\n## What Changes\n\nAdd one.\n")
        (self.folder / "design.md").write_text("One owner\n")
        (self.folder / "specs/unit/spec.md").write_text(
            "## ADDED Requirements\n\n### Requirement: One\nSystem SHALL return one.\n\n"
            "#### Scenario: owner\n- **WHEN** called\n- **THEN** one\n")
        self.tasks = self.folder / "tasks.md"
        self.tasks.write_text("- [x] 1.1 inspect\n- [ ] 1.2 implement\n")
        r = delegated()
        self.facts = dict(project="repo", change_id="change", draft=r.pop("draft"))
        self.proof = r.pop("verification")
        r.pop("technical_decision")
        self.meta = dict(r, stage="proposed", branch="feature",
                         workflow=dict(execution_mode="autonomous", playbook="feature", goal="verified"))
        self.meta["prd"]["ref"] = "openspec/changes/change/proposal.md"
        self.save()

    def git(self, *args, check=True):
        return subprocess.run(["git", *args], cwd=self.repo, text=True, capture_output=True,
                              check=check).stdout.strip()

    def save(self):
        import yaml
        (self.folder / "meta.yaml").write_text(yaml.safe_dump(self.meta))

    def step(self, **patch):
        return invoke(dict(self.facts, **patch), "--repo", self.repo)

    def prepare(self):
        result = self.step()
        self.assertEqual(result["next"], "record-decision", result)
        self.meta.update(technical_decision=result["technical_decision"], stage="implementing")
        self.save()

    def test_resume(self):
        self.prepare()
        result = self.step()
        self.assertEqual(result["execution_mode"], "guided")
        self.assertEqual(result["next"], "build")
        self.assertEqual(result["progress"], dict(completed=1,total=2,current_task="1.2 implement"))
        self.assertEqual(self.step(mode="explain")["next"], "read")
        self.assertEqual(self.step(project="other")["next"], "blocked")
        self.tasks.write_text(self.tasks.read_text().replace("[ ]","[x]"))
        self.git("add", ".")
        result = self.step()
        self.assertEqual(result["next"], "verify")
        self.proof["revision"] = self.proof["rows"][0]["revision"] = result["revision"]
        evidence = dict(review_passed=True, verification=self.proof)
        self.assertEqual(self.step(**evidence)["next"], "done")
        source = self.repo / "feature.py"
        source.write_text("first")
        dirty = self.step(**evidence)
        self.assertEqual(dirty["next"], "verify")
        self.proof["revision"] = self.proof["rows"][0]["revision"] = dirty["revision"]
        self.assertEqual(self.step(**evidence)["next"], "done")
        source.write_text("second")
        self.assertEqual(self.step(**evidence)["next"], "verify")
        self.git("add", ".")
        self.assertEqual(self.step(**evidence)["next"], "verify")
        source.write_text("third")
        self.assertNotEqual(self.step()["revision"], dirty["revision"])
        self.tasks.write_text("- [ ] changed task\n")
        self.assertEqual(self.step()["next"], "spec")
        self.git("switch", "-c", "other")
        self.assertEqual(self.step()["next"], "blocked")

    def test_direct_verification_and_shipping(self):
        self.meta["workflow"].update(quality_version=1, goal="merged")
        self.save()
        self.prepare()
        for stage in ("verification", "shipping"):
            result = self.step(playbook=stage)
            self.assertEqual(result["next"], "blocked")
            self.assertEqual(result["reason"], "implementation incomplete")
        self.tasks.write_text(self.tasks.read_text().replace("[ ]","[x]"))
        result = self.step(playbook="verification")
        self.assertEqual((result["next"], result["goal"]), ("verify", "verified"))
        rev = result["revision"]
        self.proof["revision"] = self.proof["rows"][0]["revision"] = rev
        proof = dict(review_passed=True, verification=self.proof, review=dict(revision=rev, findings=[]))
        self.assertEqual(self.step(playbook="verification", goal="merged", permissions=dict(push=True),
                                   **proof)["next"], "done")
        self.assertEqual(self.step(playbook="shipping", goal="pr", **proof)["next"], "request-permission")
        self.assertEqual(self.step(playbook="verification", repair_needed=True, repair_in_scope=True,
                                   **proof)["next"], "reassess")
        self.assertEqual(self.step(playbook="migration")["next"],"blocked")
        self.assertEqual(self.step(playbook="review")["next"], "read")
        self.meta["workflow"]["playbook"] = "bug-fix"
        self.save()
        diagnosis = dict(surface="command", command="run", failure="bad", cause="repro", evidence="trace")
        for stage in ("verification", "shipping"):
            self.assertEqual(self.step(playbook=stage)["next"], "diagnose")
            self.assertEqual(self.step(playbook=stage, diagnosis=diagnosis)["next"], "reproduce")
        self.meta["workflow"]["playbook"] = "performance"
        self.save()
        self.assertEqual(self.step(playbook="shipping", diagnosis=diagnosis)["next"], "measure")

    def test_manual_and_pending(self):
        self.meta.update({k:v for k,v in fixtures.DeliveryEvidence.receipt().items() if k in DECISION})
        self.meta["acceptance"].pop("delegation")
        self.meta["workflow"]["pending_decisions"] = ["which scope?"]
        self.save()
        self.assertEqual(self.step()["next"], "ask")
        self.assertEqual(self.step(goal="answer")["next"], "read")
        self.meta["workflow"]["pending_decisions"] = []
        self.save()
        self.assertEqual(self.step()["next"], "build")
        self.assertEqual(self.step(draft=dict(self.facts["draft"], version="v2"))["next"], "align")
        self.meta["stage"] = "abandoned"
        self.save()
        self.assertEqual(self.step()["next"], "blocked")

    def test_invalid_spec(self):
        (self.folder / "specs/unit/spec.md").write_text("invalid")
        self.assertEqual(self.step()["next"], "spec")

    def test_real_delivery(self):
        self.prepare()
        self.tasks.write_text(self.tasks.read_text().replace("[ ]", "[x]"))
        self.meta["stage"] = "verified"
        self.save()
        self.git("add", ".")
        base = self.git("-c", "user.name=Fixture", "-c", "user.email=test@example.org",
                        "commit-tree", self.git("write-tree"), "-m", "local fixture")
        tool = ROOT / "scripts/verify-delivery.py"
        receipt = self.repo / ".noraflow/delivery.json"
        receipt.parent.mkdir()

        def verify():
            self.git("add", ".")
            cmd = [sys.executable, "-B", tool, "--project", "repo", "--base", base]
            revision = subprocess.check_output(cmd+["--revision-only"], cwd=self.repo, text=True).strip()
            self.proof["revision"] = self.proof["rows"][0]["revision"] = revision
            receipt.write_text(json.dumps(dict(self.meta, draft=self.facts["draft"], verification=self.proof)))
            self.git("add", ".")
            return subprocess.run(cmd, cwd=self.repo, capture_output=True, text=True)

        ok = verify()
        self.assertEqual(ok.returncode, 0, ok.stderr)
        (self.folder / "design.md").write_text("changed design")
        bad = verify()
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("delegated design changed", bad.stderr)
        (self.folder / "design.md").write_text("One owner\n")
        restored = verify()
        self.assertEqual(restored.returncode, 0, restored.stderr)
