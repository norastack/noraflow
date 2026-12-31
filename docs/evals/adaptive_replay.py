"""Exercise native order, checkpoint and completion decisions without invoking a model."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

from tests import test_delivery as fixtures
from tests.test_intake import READY

FLOW = Path(__file__).resolve().parents[2]/"skills/noraflow/workflow.py"
HOST = "codex"


class Adaptive(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.env = dict(os.environ,NORAFLOW_METRICS="off",NORAFLOW_ROUNDS_DIR=str(self.base/"state"))
        self.data = dict(playbook="review",project="ledger",change_id="limit",revision="tree")
        self.units = [dict(id=n,task="inspect") for n in "ab"]

    def call(self, mode="--auto", checkpoint=None, host=HOST, **fields):
        cmd=[sys.executable,"-I","-B",FLOW]
        if mode:
            cmd.append(mode)
        if host:
            cmd += ["--host",host]
        if checkpoint:
            cmd += ["--checkpoint",checkpoint]
        result=subprocess.run(cmd,cwd=self.base,env=self.env,input=json.dumps(dict(self.data,**fields)),
                              text=True,capture_output=True)
        self.assertTrue(result.stdout,result.stderr)
        out=json.loads(result.stdout)
        self.assertEqual(result.returncode, int(out["next"]=="blocked"), out)
        return out

    def team(self, **extra):
        return dict(dict(objective="inspect",check="proof",units=self.units,strategy="swarm"),**extra)

    def test_policy(self):
        for work, selected in [
            ({"size":"small","independent":3},"serial"),
            ({"size":"large","independent":2,"shared_writes":True},"serial"),
            ({"size":"large","independent":3,"deterministic":True},"serial"),
            ({"size":"large","independent":3,"estimate":dict(serial=8,parallel=6,coordination=2)},"serial"),
            ({"size":"large","independent":2},"swarm"),
            ({"size":"standard","contested":True},"arena")]:
            result=self.call(playbook="investigation",workload=work)
            self.assertEqual(result["recommendation"],selected)
            self.assertEqual(result["next"],"read" if selected=="serial" else "prepare-team")
        self.assertEqual(self.call(workload=dict(size="large",independent=2))["strategy"],"interrogate")
        self.assertEqual(self.call(workload=dict(size="small"),tier="L3")["team"]["strategy"],"hybrid")
        self.assertEqual(self.call(workload=dict(size="small"),team=self.team())["delegation"],"serial")
        self.assertEqual(self.call(None,execution_mode="autonomous",team=self.team())["next"],"read")
        self.assertEqual(self.call(None,execution_mode="hybrid")["execution_mode"],"guided")

    def test_hybrid_boundary(self):
        self.assertEqual(self.call("--hybrid",host=None)["next"],"review-unavailable")
        self.assertEqual(self.call("--hybrid",revision=None)["next"],"prepare-review")
        self.assertEqual(self.call("--hybrid",team={"units":self.units})["next"],"blocked")
        self.assertEqual(self.call("--hybrid",team={"units":[dict(id="a",task="x",writes=["file"])]})["next"],"blocked")
        self.assertEqual(self.call("--hybrid",read_only=True)["team"]["orders"][0]["writes"],[])
        self.data=dict(READY,playbook="feature",tier="L1")
        self.assertEqual(self.call("--hybrid")["next"],"build")
        self.assertEqual(self.call("--hybrid",tier="L3")["next"],"approve-scope")
        self.assertEqual(self.call("--hybrid",plan_only=True)["next"],"plan")
        self.assertEqual(self.call("--hybrid",read_only=True)["next"],"read")

    def test_hybrid_cannot_self_approve_or_skip_review(self):
        self.data=dict(fixtures.DeliveryEvidence.receipt(), playbook="feature", risk_level="L1", goal="pr",
                       review_passed=True, implementation_complete=True, revision="tree")
        team=dict(author="editor")
        result=self.call("--hybrid",team=team)
        self.assertEqual(result["next"],"dispatch")
        self.assertEqual(len(result["team"]["orders"]),1)
        event=dict(id="reviewer",worker="editor",run=result["team"]["run"],status="running")
        team["events"]=[event]
        self.assertEqual(self.call("--hybrid",team=team)["next"],"blocked")
        event["worker"]="other"
        self.assertEqual(self.call("--hybrid",team=team)["next"],"wait-workers")
        team["events"].append(dict(event,status="reported",revision="tree",findings=[],
                                   evidence="read artifact",parent_check="rechecked"))
        self.assertEqual(self.call("--hybrid",team=team)["next"],"request-permission")
        self.assertEqual(self.call("--hybrid",team=team,revision="new")["next"],"blocked")

    def test_async_no_premature_repair(self):
        team=self.team()
        run=self.call(team=team)["team"]["run"]
        events=[dict(id=k,worker=k,run=run,status="running") for k in "ab"]
        team["events"]=events
        events.extend([dict(events[0],status="progress"),dict(events[1],status="notification")])
        self.assertEqual(self.call(team=team)["next"],"wait-workers")
        self.assertEqual(self.call(None,team=team)["next"],"cancel")
        for i,action in enumerate(["wait-workers","read"]):
            events.append(dict(events[i],status="reported",evidence="output",parent_check="verified",revision="tree"))
            self.assertEqual(self.call(team=team)["next"],action)

    def test_budget_reserves(self):
        budget=dict(unit="tokens",total=100,worker=40)
        team=self.team(budget=budget)
        r=self.call(team=team)
        self.assertEqual(r["next"],"conserve")
        self.assertEqual(r["team"]["budget"]["reserve"],25)
        budget["worker"]=30
        r=self.call(team=team)
        self.assertEqual(r["next"],"dispatch")
        event=dict(id="a",run=r["team"]["run"],worker="one",status="running")
        team["events"]=[event,dict(event,status="reported",revision="tree",evidence="done",used=50,parent_check="ok")]
        budget.update(spent=50)
        r=self.call(team=team)
        self.assertEqual(r["next"],"conserve")
        self.assertEqual(r["team"]["budget"]["accounted"],50)
        self.assertEqual(r["team"]["complete"],["a"])
        for amount in (-1,True,0):
            budget["worker"]=amount
            self.assertEqual(self.call(team=team)["next"],"blocked")

    def test_exhausted_round_saves_result_without_approval(self):
        team = self.team(budget=dict(unit="cents",total=80,worker=20))
        run=self.call(checkpoint="m",team=team)["team"]["run"]
        for name in ("a","b"):
            event=dict(id=name,run=run,worker=name,status="running")
            team.setdefault("events",[]).extend([event,dict(event,status="reported",
                revision="tree",used=41,artifact="SELECT 1",evidence="output",parent_check="checked")])
        result = self.call(checkpoint="m",team=team)
        self.assertEqual(result["next"],"conserve")
        self.assertEqual(set(result["team"]["checkpoint"]["artifacts"]),{"a","b"})

    def test_stale_worker_output_not_recovered(self):
        team=self.team()
        run=self.call(checkpoint="y",team=team)["team"]["run"]
        event=dict(id="a",run=run,status="running",worker="one")
        team["append"]=[event,dict(event,status="reported",revision="old",artifact="wrong",
                                   evidence="probe",parent_check="ok")]
        self.assertFalse(self.call(checkpoint="y",team=team)["team"]["checkpoint"]["artifacts"])
        result = subprocess.run([sys.executable,"-I","-B",FLOW.with_name("checkpoint.py"),"y",run,"a"],
                                text=True,env=self.env,capture_output=True)
        self.assertNotEqual(result.returncode,0)
        self.assertNotIn("wrong",result.stdout)

    def test_context_isolation(self):
        self.units[1].update(after=["a"])
        team=self.team()
        run=self.call(team=team)["team"]["run"]
        event=dict(id="a",worker="one",run=run,status="running")
        team["events"]=[event,dict(event,status="reported",revision="tree",evidence="x"*1500,parent_check="ok")]
        self.assertEqual(self.call(team=team)["next"],"blocked")
        team["events"][1]["reference"]="tmp/summary"
        order=self.call(team=team)["team"]["orders"][0]
        self.assertEqual(order["inputs"],{"a":"tmp/summary"})
        self.assertNotIn("x"*100,json.dumps(order))
        self.assertEqual(self.call(team=self.team(objective="中"*1500))["next"],"blocked")

    def test_early_selection_waits_for_stop(self):
        data=dict(playbook="architecture",goal="answer")
        team=self.team(strategy="arena",rubric=["speed","size","risk"],race="first-verified")
        run=self.call(team=team,**data)["team"]["run"]
        events=[dict(id=k,worker=k,run=run,status="running") for k in "ab"]
        events.append(dict(events[0],status="reported",evidence="result",parent_check="replayed",revision="tree"))
        team.update(events=events,winner=dict(id="a",run=run,verification="all objective checks"))
        self.assertEqual(self.call(team=team,**data)["team"]["cancel"],["b"])
        events.append(dict(events[1],status="cancelled",reason="host confirmed"))
        self.assertEqual(self.call(team=team,**data)["team"]["next"],"team-complete")
        team.pop("race")
        self.assertEqual(self.call(team=team,**data)["next"],"blocked")

    def test_recovery_across_processes(self):
        team=self.team(limit=1)
        run=self.call(checkpoint="x",team=team)["team"]["run"]
        event=dict(id="a",run=run,status="running",worker="one")
        team["append"]=[event,dict(event,status="reported",revision="tree",artifact={"sql":"select 1"},
                                   evidence="probe",parent_check="ok")]
        self.assertEqual(self.call(checkpoint="x",team=team)["team"]["complete"],["a"])
        team.pop("append")
        order=self.call(checkpoint="x",team=team)["team"]["orders"]
        self.assertEqual([x["id"] for x in order],["b"])
        self.assertEqual(self.call(checkpoint="x",team=team,revision="other")["next"],"blocked")
        response=subprocess.check_output([sys.executable,"-I","-B",FLOW.with_name("checkpoint.py"),"x",run,"a"],
                                         text=True,env=self.env)
        self.assertEqual(json.loads(response)["artifact"],{"sql":"select 1"})
        path=self.base/"state/x.json"
        self.assertEqual(path.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.call(checkpoint="../other",team=team)["next"],"blocked")
        self.assertEqual(self.call(checkpoint="x",team=dict(team,events=[]))["next"],"blocked")
        path.write_text(path.read_text().replace("select 1","select 2"))
        self.assertEqual(self.call(checkpoint="x",team=team)["next"],"blocked")


class Completion(unittest.TestCase):
    def setUp(self):
        self.reduce=runpy.run_path(str(FLOW.with_name("completion.py")))["reduce_stream"]

    def test_claude_async(self):
        rows=[dict(type="assistant",message=dict(content=[dict(type="tool_use",name="Agent",id="a")])),
              dict(type="system",subtype="task_started",task_id="abc",tool_use_id="a"),
              dict(type="result",subtype="success",result="waiting"),
              dict(type="result",subtype="success",result='{"sql":"premature"}'),
              dict(type="system",subtype="task_notification",task_id="abc",status="completed",output="partial")]
        self.assertEqual(self.reduce("claude",rows[:-1],["sql"])["next"],"wait-workers")
        self.assertEqual(self.reduce("claude",rows,["sql"])["next"],"await-final")
        rows.append(dict(type="system",subtype="permission_denied",message="denied"))
        rows.append(dict(type="result",subtype="success",result='{"sql":"select 1"}'))
        self.assertEqual(self.reduce("claude",rows,["sql"])["output"]["sql"],"select 1")
        rows.append(dict(type="result",subtype="error_max_budget_usd"))
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"private"
            result=self.reduce("claude",rows,["sql"],path)
            self.assertEqual(result["next"],"not-delivered")
            self.assertEqual(json.loads((path/result["artifacts"]["a"]).read_text()),"partial")

    def test_codex_native(self):
        def change(k):
            return dict(type="event_msg",payload=dict(type="item_completed",item=dict(
                type="SubAgentActivity",agent_thread_id="agent",kind=k)))
        rows=[change("started"),dict(type="task_complete",last_agent_message="waiting")]
        self.assertEqual(self.reduce("codex",rows,["sql"])["next"],"wait-workers")
        rows.extend([change("completed"),dict(type="item.completed",item=dict(
            type="agent_message",text='{"sql":"ok"}')),dict(type="turn.completed")])
        self.assertEqual(self.reduce("codex",rows,["sql"])["next"],"ready-for-verification")

    def test_unacknowledged_claude_worker(self):
        import uuid
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,{"CLAUDE_CONFIG_DIR":folder}):
            session=str(uuid.uuid4())
            root=Path(folder)/"projects/draft"
            children=root/session/"subagents"
            children.mkdir(parents=True)
            (root/(session+".jsonl")).touch()
            for id, call in (("w","open"),("x","elsewhere")):
                (children/f"agent-{id}.meta.json").write_text(json.dumps(dict(toolUseId=call,finished=True)))
                msg=dict(stop_reason="end_turn",content=[dict(type="text",text=id)])
                child=dict(type="assistant",agentId=id,sessionId=session,message=msg)
                (children/f"agent-{id}.jsonl").write_text(json.dumps(child)+"\n")
            events=[dict(type="assistant",sessionId=session,message=dict(content=[
                       dict(type="tool_use",name="Agent",id="open")])),
                    dict(type="result",subtype="error_max_budget_usd")]
            path=Path(folder)/"saved"
            result=self.reduce("claude",events,["sql"],path,session)
            self.assertEqual(result["next"],"not-delivered")
            self.assertEqual(list(result["artifacts"]),["open"])
            self.assertEqual(json.loads((path/result["artifacts"]["open"]).read_text()),"w")
            with self.assertRaises(ValueError):
                self.reduce("claude",events,["sql"],Path(folder)/"other",str(uuid.uuid4()))

    def test_terminal_schema(self):
        last=dict(type="result",subtype="success",result='summary\n```json\n{"line":2}\n```')
        self.assertEqual(self.reduce("claude",[last],["line"])["output"]["line"],2)
        self.assertEqual(self.reduce("claude",[last],["line","reason"])["next"],"await-final")
        last["result"] *= 2
        self.assertEqual(self.reduce("claude",[last],["line"])["next"],"await-final")

    def test_p4_collect(self):
        data = dict(action="collect",host="claude",fields=["sql"],events=[])
        def decision():
            reply = subprocess.check_output([sys.executable,"-B",FLOW],text=True,
                input=json.dumps(dict(playbook="eval",learning=data)))
            return json.loads(reply)["learning"]
        data["events"].append(dict(type="result",subtype="success",result="still working"))
        self.assertEqual(decision()["next"],"await-final")
        data["events"].append(dict(type="result",subtype="success",structured_output={"sql":"select 1"}))
        self.assertEqual(decision()["next"],"ready-for-verification")
