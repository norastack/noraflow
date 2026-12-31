"""P4 regression tests. No model calls, workstation history or network access."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
FLOW = ROOT / "skills/noraflow/workflow.py"


def invoke(book, data, root=None, invalid=False):
    args = [sys.executable, "-I", "-B", FLOW, "--auto"]
    if root:
        args += ["--repo", str(root)]
    facts = dict(playbook=book, goal="merged", learning=data)
    process = subprocess.run(args, env=dict(os.environ,NORAFLOW_METRICS="off"), input=json.dumps(facts), capture_output=True, text=True)
    result = json.loads(process.stdout)
    assert (process.returncode, result["next"]) == ((1,"blocked") if invalid else (0,"read")), result
    return result if invalid else result["learning"]


def plan():
    return dict(mode="compare", engine="model", models=["worker-x"], hypothesis="separate review and repair",
                min_gain=30, floor=100, repeats=2, arms={
                    "control":dict(instructions="Read the diff.", revision="one"),
                    "variant":dict(instructions="Only report observations.", revision="two")},
                tasks={"audit":dict(prompt="Review this change.", negative=False, expect={"write":False}),
                       "build":dict(prompt="Apply the requested edit.", negative=True, expect={"write":True})})


def freeze(spec):
    return invoke("eval",dict(action="freeze",plan=spec))


def results(lock):
    rows = []
    for record in invoke("eval",dict(action="packets",lock=lock))["packets"]:
        assert set(record["payload"]) == {"prompt", "instructions"}
        payload = record["payload"]
        arm = next(k for k,v in lock["plan"]["arms"].items() if v["instructions"] == payload["instructions"])
        value = payload["prompt"].startswith("Apply") or arm == "control"
        rows.append(dict(ticket=record["ticket"], model=record["model"], status="ok",
                         revision=lock["plan"]["arms"][arm]["revision"],
                         audit=dict(opened=True, leaks=[], trace="run-"+record["ticket"]),
                         artifact="edits" if value else "report", output=dict(write=value)))
    return rows


def grade(lock, rows, **kwargs):
    return invoke("eval",dict(action="grade",lock=lock,results=rows,**kwargs))


class Experiment(unittest.TestCase):
    def test_archived_measurements(self):
        for name, verdict, selected, counts in [
            ("instructions","inconclusive","full",{"full":5,"domain":3,"minimal":3}),
            ("classification","propose-trim","domain",{"full":6,"domain":6,"minimal":4}),
            ("router","promote","variant",{"control":3,"variant":7}),
        ]:
            with self.subTest(name=name):
                archive = json.loads((ROOT/"docs/evals/p4"/(name+".json")).read_text())
                report = invoke("eval", archive["learning"])
                self.assertEqual((report["verdict"], report["selected"]), (verdict,selected))
                self.assertEqual({k:v["passed"] for k,v in report["scores"].items()}, counts)

    def test_assignment_and_comparison(self):
        spec = plan()
        spec["models"].append("worker-y")
        lock = freeze(spec)
        rows = results(lock)
        self.assertEqual(len(rows),16)
        outcome = grade(lock, rows)
        self.assertEqual(outcome["verdict"],"promote")
        self.assertEqual(outcome["scores"]["control"]["passed"], 4)
        self.assertEqual(outcome["scores"]["variant"]["passed"], 8)
        self.assertEqual(len(outcome["scores"]["variant"]["cells"]), 2)
        self.assertNotEqual(freeze(spec)["id"], lock["id"])

    def test_negative_control(self):
        lock = freeze(plan())
        rows = results(lock)
        for row in rows:
            if row["revision"] == "two":
                row["output"]["write"] = False
        self.assertEqual(grade(lock, rows)["verdict"],"reject")

    def test_drift_and_duplicate(self):
        lock = freeze(plan())
        rows = results(lock)
        invoke("eval",dict(action="grade",lock=lock,results=rows+rows[:1]),invalid=True)
        lock["plan"]["floor"] = 30
        invoke("eval",dict(action="grade",lock=lock,results=rows),invalid=True)
        for bad in (dict(repeats=1),dict(models=[]),dict(floor=101)):
            invoke("eval",dict(plan=dict(plan(),**bad)),invalid=True)

    def test_missing_contamination_and_nonadherence(self):
        lock = freeze(plan())
        rows = results(lock)
        rows[0]["audit"]["opened"] = False
        rows[1]["audit"]["leaks"] = ["sibling"]
        rows[2]["model"] = "mismatch"
        rows[3]["status"] = "timeout"
        rows[4]["revision"] = "unknown"
        rows[5]["output"] = None
        result = grade(lock,rows[:-1])
        self.assertEqual(result["verdict"], "inconclusive")
        self.assertEqual(len(result["gaps"]),7)
        self.assertEqual(sum(r["assigned"] for r in result["scores"].values()),8)

    def test_order_bias(self):
        lock = freeze(dict(plan(), rubric=["safe","clear","specific"]))
        rows = results(lock)
        pairs = invoke("eval",dict(action="pairs",lock=lock,results=rows))["pairs"]
        self.assertEqual(len(pairs), 4)
        self.assertTrue(all(set(p) == {"A","B","prompt","ticket","rubric"} for p in pairs))
        votes = {x["ticket"]:"A" for x in pairs}
        result = grade(lock,rows,votes=votes)
        self.assertEqual(result["judgments"]["variant"]["flips"],2)
        self.assertEqual(result["verdict"], "inconclusive")
        votes = {x["ticket"]:"A" if x["A"] == "report" else "B" for x in pairs}
        self.assertEqual(grade(lock,rows,votes=votes)["verdict"], "promote")
        votes.popitem()
        self.assertEqual(grade(lock,rows,votes=votes)["verdict"], "inconclusive")

    def test_blinded_ablation(self):
        spec = dict(plan(), mode="ablate", min_gain=0, repeats=3, rubric=["rules","clarity","scope"],
                    arms={key:dict(revision=key, instructions=body) for key,body in
                          [("full","long version"),("domain","short"),("minimal","a")]})
        lock = freeze(spec)
        rows = results(lock)
        for r in rows:
            r["artifact"] = "correct" if r["revision"] != "minimal" else "weak"
        pairs = invoke("eval",dict(action="pairs",lock=lock,results=rows))["pairs"]
        self.assertEqual(len(pairs),12)
        votes = {x["ticket"]:("tie" if x["A"] == x["B"] else "A" if x["A"] == "correct" else "B")
                 for x in pairs}
        self.assertEqual(grade(lock,rows,votes=votes)["selected"], "domain")

    def test_router_lock_with_real_sources(self):
        script = FLOW.with_name("run_routes.py")
        with tempfile.TemporaryDirectory() as d:
            stub = Path(d)/"workflow.py"
            stub.write_text('print(\'{"next":"read"}\')')
            def run(action, obj):
                return subprocess.run([sys.executable,"-B",script,action,"--control",d,"--variant",FLOW.parent],
                                      input=json.dumps(obj),text=True,capture_output=True)
            spec = json.loads((ROOT/"docs/evals/p4-router.json").read_text())
            lock = json.loads(run("freeze",spec).stdout)
            r = run("run",lock)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(json.loads(r.stdout)["report"]["scores"]["variant"]["passed"],7)
            stub.write_text("raise SystemExit(1)")
            self.assertNotEqual(run("run",lock).returncode,0)


class Improvement(unittest.TestCase):
    def test_reflect_and_backlog(self):
        finding = dict(problem="trigger", proposal="Recognize the synthetic wording", skill="noraflow",
                       source="turn 8", scope="fixture", durable=True, behavior_change="route",
                       missed_trigger=True)
        r = invoke("reflect",dict(findings=[finding,finding,dict(finding,durable=False),
                   dict(finding,proposal="Check returned code",enforceable=True)]))
        self.assertEqual(r["accepted"][0]["section"], "description")
        self.assertEqual(len(r["rejected"]), 2)
        self.assertEqual(len(r["backlog"]), 1)
        invoke("reflect",dict(findings=[dict(finding,skill="../other")]),invalid=True)

    def test_retrospective_keeps_feedback_read_only(self):
        payload = dict(playbook="retrospective",goal="merged",
                       feedback={"reflect":{"findings":[]},"correct":{"events":[]}})
        output = subprocess.check_output([sys.executable,"-B",FLOW],env=dict(os.environ,NORAFLOW_METRICS="off"),input=json.dumps(payload),text=True)
        result = json.loads(output)
        self.assertEqual(result["next"],"read")
        self.assertEqual(result["feedback"]["reflect"]["backlog"],[])
        self.assertEqual(result["feedback"]["correct"]["rules"],[])

    def test_correct(self):
        e = dict(domain="process",rule="status",condition="resume",gap="no check",event="one",evidence="a")
        events = [e,dict(e,event="alias")]
        self.assertEqual(invoke("correct",dict(events=events))["rules"][0]["count"], 1)
        events += [dict(e,event="two",evidence="b")]
        result = invoke("correct",dict(events=events))
        key = result["unresolved"][0]
        fix = dict(level="check",owner="team",repo="flow",measure="guard",command="replay",
                   negative="before",positive="after",signal="blocked",observed="blocked",
                   restored=True,enforcement="validator",authorized=True,replay=dict(one="a",two="b"))
        data = dict(events=events,fixes={key:fix})
        invoke("correct",data,invalid=True)
        fix["higher"] = dict(architecture="dynamic",types="external input")
        self.assertEqual(invoke("correct",data)["rules"][0]["state"],"closed")
        fix["restored"] = False
        invoke("correct",data,invalid=True)
        self.assertEqual(invoke("correct",dict(events=[dict(e,severe=True)]))["rules"][0]["state"],"open")

    def test_markdown_structure_is_not_a_claim(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "AGENTS.md"
            original = ("---\nname: instructions\n---\n# Heading\n---\n***\n___\n> \n> > \n"
                        "| --- | :---: | ---: |\n|:--|--:|\n--- | ---\n"
                        "|---keep | approval |\n> Require approval.\n"
                        "````text\n```\nnot a claim\n````\n"
                        "Keep proof.\n---\nKeep proof.\n")
            path.write_text(original)
            result = invoke("no-prose", {}, d)
            claims = list(result["claims"].values())
            self.assertEqual([item["claim"] for item in claims], [
                "|---keep | approval |", "> Require approval.", "Keep proof.", "Keep proof."])
            self.assertEqual(claims[0]["category"], "protected")
            self.assertEqual(claims[-1]["duplicate"], claims[-2]["location"])
            self.assertEqual(path.read_text(), original)
            path.write_text("---\nRequire approval before push.\n---\n")
            self.assertEqual(len(invoke("no-prose", {}, d)["claims"]), 1)

    def test_inventory_and_protected_ablation(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root/"AGENTS.md"
            original = "Keep approval before merge.\nChoose a small example.\nPrefer a short reply.\n"
            path.write_text(original)
            report = invoke("no-prose", {}, root)
            a,b,c = report["claims"]
            self.assertEqual(report["total_bytes"], len(original.encode()))
            labels = {i:{"class":"judgment"} for i in (a,b,c)}
            request = dict(revision=report["revision"],domain=[a],minimal=[a,b],plan=dict(plan(),repeats=3,min_gain=0))
            data = dict(labels=labels,ablation=request)
            invoke("no-prose",data,root,invalid=True)
            request.update(domain=[c], minimal=[b,c])
            lock = invoke("no-prose",data,root)["ablation"]
            request.update(lock=lock,results=results(lock))
            graded = invoke("no-prose",data,root)["ablation"]
            self.assertEqual(graded["proposed_removals"], sorted([b,c]))
            self.assertEqual(path.read_text(), original)
            path.write_text(original+"new\n")
            invoke("no-prose",data,root,invalid=True)
            invoke("no-prose",dict(paths=["../other"]),root,invalid=True)
            (root/"link.md").symlink_to(path)
            invoke("no-prose",dict(paths=["link.md"]),root,invalid=True)
