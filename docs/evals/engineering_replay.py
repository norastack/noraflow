"""Replay the same public JSON protocol under both native host profiles."""
from pathlib import Path
import json
import os
import runpy
import subprocess
import sys
import unittest

from tests import test_delivery as fixtures
from tests.test_intake import READY

ROOT = Path(__file__).resolve().parents[2]
FLOW = ROOT / "skills/noraflow/workflow.py"
VALIDATE = runpy.run_path(str(ROOT / "scripts/verify-delivery.py"))["validate"]
HOST = "codex"


def invoke(facts, *flags):
    cmd = [sys.executable, "-B", FLOW, *flags]
    result = subprocess.run(cmd, env=dict(os.environ,NORAFLOW_METRICS="off"), input=json.dumps(facts), text=True, capture_output=True)
    if not result.stdout:
        raise AssertionError(result.stderr)
    value = json.loads(result.stdout)
    if (value["next"] == "blocked") != (result.returncode != 0):
        raise AssertionError(value)
    return value


def run_team(data):
    return invoke(data, "--auto", "--host", HOST)


def observation():
    return dict(id="f", root="cutoff", severity="major", location="quota.py:5", kind="runtime",
                expected="accepted", actual="rejected", command="test boundary")


def check():
    return dict(verdict="keep", proof="line 4", observed="rejected", command="test boundary",
                revision="tree", reason="exclusive start")


def diagnosed():
    return dict(surface="public API", command="boundary", failure="rejected",
                cause="cutoff", evidence="trace A", failures=[])


def sample(revision, n):
    return dict(revision=revision, samples=[n+1,n,n-1], method="p99 ms", workload="mixed",
                environment="local", proof="trace "+revision, correct=True)


class Engineering(unittest.TestCase):
    def setUp(self):
        self.facts = dict(fixtures.DeliveryEvidence.receipt(), playbook="bug-fix", risk_level="L1",
                          revision="tree", review_passed=True, diagnosed=True)
        self.d = diagnosed()

    def test_premise_and_breaker(self):
        self.assertEqual(invoke(self.facts)["next"], "diagnose")
        self.facts["diagnosis"] = self.d
        self.assertEqual(invoke(self.facts)["next"], "build")
        attempt = dict(gate="timeout", premise="SQL", observed="slow")
        self.d["failures"] = [attempt, attempt]
        self.assertEqual(invoke(self.facts)["next"], "test-premise")
        self.d["probe"] = dict(attempt, command="profile", prediction="query>50ms", supported=False)
        self.assertEqual(invoke(self.facts)["next"], "reassess")
        self.d["revised_hypothesis"] = "pool"
        self.assertEqual(invoke(self.facts)["next"], "reassess")
        self.d["failures"].append(attempt)
        self.assertEqual(invoke(self.facts, "--auto")["next"], "blocked")
        self.assertEqual(invoke(dict(self.facts, goal="answer"))["next"], "read")

    def test_original_surface(self):
        self.facts.update(implementation_complete=True, diagnosis=self.d)
        for patch in ({}, {"command":"unit"}, {"revision":"past"}, {"surface":"stub"},
                      {"passed":False}, {"actual":"rejected"}):
            self.d["after"] = dict(dict(surface="public API", command="boundary", actual="accepted",
                                       revision="tree", passed=True), **patch)
            self.assertEqual(invoke(self.facts)["next"], "reproduce" if patch else "done")

    def test_benchmark(self):
        self.facts.update(playbook="performance", diagnosis=self.d)
        self.assertEqual(invoke(self.facts)["next"], "measure-baseline")
        measurement = dict(baseline=sample("base",50), metric="latency", unit="ms", noise=2,
                           direction="min", target=30, bottleneck="pool")
        self.facts.update(benchmark=measurement, implementation_complete=True)
        self.assertEqual(invoke(self.facts)["next"], "measure")
        for n, step in [(49,"reassess"), (40,"reassess"), (29,"done")]:
            measurement["candidate"] = sample("tree",n)
            self.assertEqual(invoke(self.facts)["next"], step)
        for patch in (dict(samples=[1]), dict(environment="prod"), dict(workload="empty"),
                      dict(correct=False), dict(revision="other"), dict(samples=[1,False,3])):
            measurement["candidate"] = dict(sample("tree",10), **patch)
            self.assertEqual(invoke(self.facts)["next"], "blocked")

    def test_bounded_experiment(self):
        bench = dict(baseline=sample("base",50), metric="latency", unit="ms", direction="min",
                     target=20, noise=3, bottleneck="sort", candidate=sample("tree",49), budget=2)
        self.facts.update(playbook="performance", diagnosis=self.d, benchmark=bench, implementation_complete=True)
        result = invoke(self.facts)
        self.assertEqual(result["next"], "next-experiment")
        self.assertEqual(result["benchmark"]["disposition"], "revert")
        bench.update(attempt=2, candidate=sample("tree",25))
        self.assertEqual(invoke(self.facts)["next"], "reassess")
        bench.update(attempt=3)
        self.assertEqual(invoke(self.facts)["next"], "blocked")

    def test_review(self):
        report = dict(revision="tree", findings=[observation(), dict(observation(), id="g"),
                                               dict(observation(),id="x")])
        facts = dict(self.facts, playbook="review", review=report)
        self.assertEqual(invoke(facts)["review"]["pending"], ["f","g","x"])
        report["checks"] = dict(f=check(), g=check(), x=dict(check(), verdict="drop", reason="wrong scope"))
        result = invoke(facts)
        self.assertEqual(result["next"], "read")
        self.assertEqual(result["review"]["confirmed"], {"cutoff":["f","g"]})
        self.assertEqual(result["review"]["dropped"], [dict(id="x",reason="wrong scope")])
        facts.update(playbook="feature", implementation_complete=True, goal="merged")
        self.assertEqual(invoke(facts)["next"], "reassess")
        report["checks"]["f"]["revision"] = "past"
        self.assertEqual(invoke(facts)["next"], "blocked")

    def test_static_rule_and_quality_receipt(self):
        data = dict(fixtures.DeliveryEvidence.receipt(), workflow=dict(quality_version=1,playbook="feature"))
        data["review"] = dict(revision="tree", findings=[dict(observation(), kind="static", rule="R")],
                              checks=dict(f=dict(check(),rule="R")))
        with self.assertRaises(ValueError):
            VALIDATE(data, "repo", "tree")
        data["review"]["findings"][0]["severity"] = "minor"
        self.assertEqual(VALIDATE(data, "repo", "tree"), "change")
        data["review"]["checks"]["f"]["rule"] = "other"
        with self.assertRaises(ValueError):
            VALIDATE(data, "repo", "tree")

    def test_principle_routing(self):
        for book in ("bug-fix","performance","review","architecture","retrospective"):
            rules = invoke(dict(playbook=book))["principles"]
            self.assertIn("understand-before-acting", rules)
            for name in rules:
                self.assertTrue((FLOW.parent/"principles"/(name+".md")).is_file())


class NativeTeams(unittest.TestCase):
    def setUp(self):
        self.team = dict(objective="check sample", check="exercise boundary",
                         units=[dict(id=k,task="compare") for k in "ab"], events=[])
        self.data = dict(project="demo", change_id="id", revision="tree", playbook="review", team=self.team)

    def event(self, unit, status, worker=None, **fields):
        run = run_team(self.data)["team"]["run"]
        self.team["events"].append(dict(run=run,id=unit,status=status,worker=worker or unit,**fields))

    def finish(self, unit, **extras):
        self.event(unit, "running")
        self.event(unit, "reported", revision="tree", evidence="ran", parent_check="rerun", **extras)

    def test_boundaries(self):
        self.assertEqual(invoke(self.data, "--host", HOST)["delegation"], "serial")
        self.assertEqual(invoke(self.data, "--auto")["delegation"], "serial")
        self.assertEqual(run_team(dict(self.data, mode="explain"))["next"], "read")
        self.assertEqual(run_team(dict(self.data, playbook="feature"))["next"], "align")
        self.assertEqual(run_team(dict(READY, playbook="feature", team=self.team,tier="L3"))["next"],
                         "approve-scope")
        self.team["units"][0]["writes"] = ["src"]
        self.assertEqual(run_team(self.data)["next"], "blocked")

    def test_swarm(self):
        self.team.update(strategy="swarm", units=[dict(id=k, task=k) for k in "abcd"]+
                         [dict(id="e",task="combine",after=["a","d"])])
        self.assertEqual(len(run_team(self.data)["team"]["orders"]), 3)
        for k in "abc":
            self.event(k, "running")
        self.assertEqual(run_team(self.data)["next"], "wait-workers")
        self.assertEqual(invoke(self.data)["next"], "cancel")
        for k in "abc":
            self.event(k, "reported", revision="tree", evidence=k, parent_check="ok")
        self.finish("d")
        self.assertEqual(run_team(self.data)["team"]["orders"][0]["inputs"], {"a":"a","d":"ran"})
        self.finish("e")
        self.assertEqual(run_team(self.data)["team"]["next"], "team-complete")
        self.assertEqual(run_team(dict(self.data, revision="new"))["next"], "blocked")

    def test_swarm_ownership(self):
        data = dict(READY, tier="L1", playbook="feature", team=self.team, revision="tree")
        self.team.update(strategy="swarm")
        self.data = data
        self.team["units"][0]["writes"] = ["src"]
        for path in ("src/file", "SRC", "../bad", "/bad", "x/../y", ".git/index"):
            self.team["units"][1]["writes"] = [path]
            self.assertEqual(run_team(data)["next"], "blocked", path)
        self.team["units"][1]["writes"] = ["test"]
        self.finish("a", changed=["src/file"])
        self.finish("b", changed=["test/file"])
        self.assertEqual(run_team(data)["next"], "integrate")
        self.team["events"][-1]["changed"] = ["other"]
        self.assertEqual(run_team(data)["next"], "blocked")

    def test_inline_host_and_missing_start(self):
        response = subprocess.check_output([sys.executable, "-B", FLOW, "--auto", "--host", HOST,
                                            "--json", json.dumps(self.data)], env=dict(os.environ,NORAFLOW_METRICS="off"), text=True)
        self.assertEqual(json.loads(response)["next"], "dispatch")
        self.event("a","reported", revision="tree", parent_check="verified", evidence="result", findings=[])
        self.assertEqual(run_team(self.data)["next"], "blocked")
        self.team["stop"] = True
        self.assertEqual(run_team(self.data)["next"], "cancel")

    def test_timeout_and_revision(self):
        self.event("a", "running")
        self.event("a", "timeout", reason="expired")
        self.assertEqual(run_team(self.data)["team"]["orders"][0]["attempt"], 2)
        self.event("a", "running", "replacement")
        self.event("a", "reported", "replacement", revision="past", evidence="old")
        self.assertEqual(run_team(self.data)["team"]["gaps"], {"a":"wrong revision"})

    def test_interrogate(self):
        for unit in "ab":
            self.finish(unit, findings=[observation()])
        self.assertEqual(run_team(self.data)["next"], "review-evidence")
        self.team["checks"] = {n+"/f":check() for n in "ab"}
        result = run_team(self.data)
        self.assertEqual(result["review"]["confirmed"]["cutoff"], ["a/f","b/f"])
        self.assertEqual(result["next"], "read")
        self.assertFalse(result["review"]["passed"])

    def test_arena(self):
        self.data.update(playbook="architecture", goal="answer")
        self.team.update(strategy="arena",rubric=["cost","behavior","clarity"])
        first = run_team(self.data)["team"]
        self.assertNotIn("rubric",first["orders"][0])
        for n in "ab":
            self.finish(n)
        self.assertEqual(run_team(self.data)["next"], "cross-judge")
        scores = {"a":[4,5,3], "b":[5,4,4]}
        self.team["scores"] = dict(run=first["run"], judge="a", parent=scores, judge_scores=scores)
        self.assertEqual(run_team(self.data)["next"], "blocked")
        self.team["scores"]["judge"] = "independent"
        self.assertEqual(run_team(self.data)["next"], "synthesize")
        self.team["selection"] = dict(run=first["run"], base="b", reason="boundary", grafts="none",
                                      verification="reran cases")
        self.assertEqual(run_team(self.data)["team"]["next"], "team-complete")
