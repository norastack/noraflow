"""Only artificial host logs in a private home. Never read developer sessions in CI."""
from contextlib import closing
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from unittest.mock import patch

from tests import test_delivery as fixtures

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ROOT/"skills/noraflow/workflow.py"
SECRET = "private-demo-do-not-collect"


def event(kind, **fields):
    return dict(type="event_msg", payload=dict(type=kind, **fields))


def tokens(n=120):
    return event("token_count", info=dict(total_token_usage=dict(input_tokens=n,output_tokens=10),
                 last_token_usage=dict(input_tokens=120, cached_input_tokens=100, output_tokens=10),
                 model_context_window=1000))


class Metrics(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.sid = str(uuid.uuid4())
        self.env = dict(HOME=str(self.root), PATH=os.defpath, CODEX_THREAD_ID=self.sid,
                        NORAFLOW_METRICS_DIR=str(self.root/"state"))
        self.cli = ENTRY.with_name("metrics.py")
        self.log = self.root/".codex-desktop/sessions/2026/01/04"/("rollout-"+self.sid+".jsonl")
        self.db = self.root/"state/local.sqlite3"
        self.cli_call("enable")
        self.facts = dict(fixtures.DeliveryEvidence.receipt(), playbook="feature", risk_level="L1",
                          revision="tree", review_passed=True, implementation_complete=True,
                          original=SECRET)

    def cli_call(self, *args):
        return json.loads(subprocess.check_output([sys.executable,"-I","-B",self.cli,*args],
                                                 cwd=self.root, env=self.env, text=True))

    def act(self, **kwargs):
        cmd = [sys.executable,"-I","-B",ENTRY]
        data = json.dumps(dict(self.facts, **kwargs))
        result = subprocess.run(cmd, input=data, text=True, capture_output=True, cwd=self.root, env=self.env)
        return json.loads(result.stdout)

    def append(self, *rows):
        self.log.parent.mkdir(parents=True,exist_ok=True)
        with self.log.open("a") as f:
            for row in rows:
                f.write(json.dumps(row)+"\n")

    def turn(self, ident):
        self.append(event("task_started",turn_id=ident),tokens(),tokens())

    def summary(self):
        return self.cli_call("report")["summary"]

    def test_codex_usage_dedup_and_late_output(self):
        self.turn("unrelated")
        self.append(event("task_complete",last_agent_message=SECRET))
        self.turn("first")
        for _ in range(2):
            self.assertEqual(self.act()["next"],"done")
        self.assertEqual(self.summary()["pending_turns"],1)
        self.append(tokens(240),event("task_complete",last_agent_message=SECRET))
        report = self.summary()
        self.assertEqual((report["input_tokens"],report["cached_input_tokens"],report["output_tokens"]),
                         (240,200,20))
        self.assertEqual((report["interactions"],report["max_context_pct"],report["pending_turns"]),(1,12,0))
        self.assertEqual(report["verified_pct"],100)
        self.assertIsNone(report["rollback_pct"])
        self.assertEqual(self.db.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.db.parent.stat().st_mode & 0o777,0o700)
        for value in (SECRET,self.sid,str(self.root)):
            self.assertNotIn(value.encode(), self.db.read_bytes())

    def test_claude_usage_and_tool_turns(self):
        self.env["CLAUDE_CODE_SESSION_ID"] = self.sid
        self.log=self.root/".claude/projects/-ledger"/(self.sid+".jsonl")
        def answer(id, count):
            return dict(type="assistant",message=dict(id=id,usage=dict(input_tokens=8,output_tokens=count,
                cache_read_input_tokens=10, cache_creation_input_tokens=4)))
        self.append(dict(type="user",uuid="a",message=dict(content=SECRET)),
                    dict(type="user",isMeta=True,uuid="m",message=dict(content="meta")),
                    answer("one",2),answer("one",3))
        self.act()
        self.append(dict(type="user",uuid="tool",message=dict(content=[dict(type="tool_result")])),
                    answer("two",8),dict(type="system",subtype="stop_hook_summary"))
        self.act()
        report=self.cli_call("report","--client","claude")["summary"]
        self.assertEqual((report["interactions"],report["input_tokens"],report["output_tokens"]),(1,44,11))
        self.assertEqual(report["cached_input_tokens"],20)
        self.assertIsNone(report["max_context_pct"])
        self.assertEqual(self.cli_call("report","--client","codex")["summary"]["tasks"],0)

    def test_repair_and_quality(self):
        self.turn("a")
        for _ in range(3):
            self.assertEqual(self.act(repair_needed=True,repair_in_scope=True)["next"],"debug")
        self.turn("b")
        self.assertEqual(self.act(review_passed=False)["next"],"verify")
        for _ in range(2):
            self.act(repair_needed=True,repair_in_scope=True)
        self.turn("c")
        result=self.act()
        self.assertEqual(result["metrics_hint"]["repairs"],2)
        report=self.summary()
        self.assertEqual((report["tasks"],report["interactions"],report["rework_rounds"]),(1,3,2))
        self.assertEqual((report["first_pass_pct"],report["verified_pct"],report["rework_pct"]),(0,100,100))
        self.act(revision="stale")
        self.assertEqual(self.summary()["verified_pct"],0)

    def test_read_only_not_delivery(self):
        self.turn("a")
        self.act(playbook="review")
        self.assertEqual(self.summary()["checked_tasks"],0)
        self.assertIsNone(self.summary()["verified_pct"])
        prior=self.summary()
        self.act(playbook="metrics")
        self.act(playbook="eval",learning={"action":"metrics"})
        self.assertEqual(self.summary(),prior)

    def test_no_transcript_unknown(self):
        self.act()
        report=self.summary()
        self.assertIsNone(report["interactions"])
        self.assertIsNone(report["input_tokens"])
        self.assertEqual(report["checked_tasks"],1)

    def test_ambiguous_turn_not_double_charged(self):
        self.turn("x")
        self.act()
        self.act(change_id="other",playbook="review")
        report=self.summary()
        self.assertEqual(report["tasks"],2)
        self.assertIsNone(report["input_tokens"])

    def test_faults_do_not_change_decision(self):
        self.db.write_bytes(b"not sqlite")
        self.db.chmod(0o600)
        self.assertEqual(self.act()["next"],"done")

    def test_opt_out_and_purge(self):
        self.turn("a")
        self.act(metrics_off=True)
        self.env["CI"]="true"
        self.act()
        self.env.pop("CI")
        self.env["NORAFLOW_METRICS"]="off"
        self.act()
        self.env.pop("NORAFLOW_METRICS")
        self.assertFalse(self.db.exists())
        self.act()
        self.assertEqual(self.summary()["tasks"],1)
        self.cli_call("disable")
        self.act(playbook="review",change_id="more")
        self.assertEqual(self.summary()["tasks"],1)
        self.cli_call("purge","--yes")
        self.assertEqual(self.summary()["tasks"],0)

    def test_retention(self):
        self.turn("a")
        self.act()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE tasks SET updated=0")
        self.assertEqual(self.summary()["tasks"],0)
        with closing(sqlite3.connect(self.db)) as db, db:
            self.assertEqual(db.execute("SELECT count(*) FROM turns").fetchone()[0],0)

    def test_identity_and_repeated_steps(self):
        self.turn("first")
        response = self.act(draft={}, project="repo", change_id="change", questions=["scope?"])
        self.assertEqual(response["next"], "ask")
        self.turn("second")
        self.act()
        self.assertEqual(self.summary()["tasks"],1)
        self.assertEqual(self.summary()["interactions"],2)
        self.assertEqual(self.summary()["decision_stops"],1)

    def test_failed_assertions_and_rollback(self):
        self.turn("first")
        self.facts["verification"]["rows"][0]["status"]="fail"
        self.assertEqual(self.act()["next"],"verify")
        self.assertEqual(self.summary()["first_pass_pct"],0)
        self.facts["verification"]["rows"][0]["status"]="pass"
        self.turn("second")
        self.act(rolled_back=True,merged=True)
        summary=self.summary()
        self.assertEqual(summary["verified_pct"],100)
        self.assertEqual(summary["rollback_pct"],100)
        self.assertEqual(summary["merged_tasks"],1)

    def test_no_expansion_and_missing_usage(self):
        self.turn("current")
        self.append(event("token_count",info={"last_token_usage":{}}))
        self.act()
        self.assertIsNone(self.summary()["input_tokens"])
        self.assertEqual(self.summary()["interactions"],1)
        self.env["CODEX_THREAD_ID"]="../other"
        self.act(change_id="more")
        self.assertEqual(self.summary()["tasks"],1)

    def test_p4_windows(self):
        with patch.dict(os.environ,self.env,clear=True):
            m=runpy.run_path(str(self.cli))
            now=int(time.time())
            with m["database"]() as db:
                for i in range(10):
                    old=i<5
                    sample=dict(turn=str(i), input=100 if old else 160, output=40,cached=50,calls=1,
                                complete=True, peak=80,peak_pct=10)
                    result=dict(playbook="feature",goal="verified",execution_mode="guided",
                                next="done" if old else "debug")
                    m["record"](db,"codex",self.sid,dict(self.facts,change_id=str(i),repair_needed=not old),
                                result,now-16*86400 if old else now,sample)
        report=self.act(playbook="eval", learning=dict(action="metrics"))["metrics"]
        self.assertEqual(report["decision"],"investigate")
        self.assertIn("median_input",report["cohorts"][0]["signals"])
        self.assertIn("rework_pct",report["cohorts"][0]["signals"])
        self.assertEqual(report["summary"]["tasks"],5)
        self.assertTrue(all(item["next"]=="eval" for item in report["p4"]))
        self.assertEqual(self.cli_call("report","--project","other")["decision"],"observe")
        self.assertEqual(self.act(playbook="retrospective")["metrics"]["p4"],report["p4"])

    def codex_worker(self, agent, parent, root="a", done=True, nested=None):
        path = self.log.with_name("rollout-"+agent+".jsonl")
        data = [
            dict(type="session_meta", payload=dict(source=dict(subagent=dict(
                thread_spawn=dict(parent_thread_id=parent))))),
            event("task_started",turn_id="old",root_turn_id="previous"),
            tokens(),event("task_complete"),
            event("task_started",turn_id=agent+"-work",root_turn_id=root),
            tokens(), # previous cumulative snapshot replayed by the host
            tokens(240),tokens(240),
        ]
        if nested:
            data.append(self.link(nested))
        if done:
            data.append(event("task_complete"))
        path.write_text("".join(json.dumps(x)+"\n" for x in data))
        return path

    def link(self, agent):
        return event("item_completed",item=dict(type="SubAgentActivity",agent_thread_id=agent,kind="started"))

    def test_codex_parallel_nested_and_replayed_counts(self):
        a,b,c = [str(uuid.uuid4()) for _ in range(3)]
        self.turn("a")
        self.append(self.link(a),self.link(b),self.link(b),event("task_complete"))
        self.codex_worker(a,self.sid,nested=c)
        self.codex_worker(b,self.sid)
        self.codex_worker(c,a)
        for _ in range(2):
            self.act()
            report=self.cli_call("report","--project","repo","--change-id","change")
            self.assertEqual(report["summary"]["interactions"],1)
            usage=report["tasks"][0]["usage"]
            self.assertEqual(usage["agents"],3)
            self.assertEqual(usage["main"]["total_tokens"],130)
            self.assertEqual(usage["children"]["total_tokens"],390)
            self.assertEqual(usage["total"]["total_tokens"],520)
            self.assertEqual(usage["total"]["cached_input_tokens"],400)
            self.assertEqual(usage["total"]["peak_input"],120)
            self.assertEqual(usage["status"],"complete")
            self.assertEqual(len(usage["workers"]),3)
        self.assertNotIn(a.encode(),self.db.read_bytes())
        self.cli_call("purge","--yes")
        with closing(sqlite3.connect(self.db)) as db, db:
            self.assertEqual(db.execute("SELECT count(*) FROM agent_usage").fetchone()[0],0)

    def test_late_worker_only_counts_new_usage(self):
        a=str(uuid.uuid4())
        self.turn("a")
        self.append(self.link(a),event("task_complete"))
        self.act()
        usage=self.summary()["usage"]
        self.assertEqual(usage["status"],"pending")
        self.assertIsNone(usage["total"]["total_tokens"])
        self.assertEqual(usage["observed_tokens"],130)
        path=self.codex_worker(a,self.sid,done=False)
        self.assertEqual(self.summary()["usage"]["total"]["total_tokens"],260)
        with path.open("a") as f:
            for row in (tokens(360),event("task_complete")):
                f.write(json.dumps(row)+"\n")
        usage=self.summary()["usage"]
        self.assertEqual(usage["status"],"complete")
        self.assertEqual(usage["total"]["total_tokens"],390)
        self.assertEqual(usage,self.summary()["usage"])
        self.turn("b")
        self.append(self.link(a),event("task_complete"))
        with path.open("a") as f:
            for row in (event("task_started",turn_id="new",root_turn_id="b"),tokens(360),
                        tokens(480),event("task_complete")):
                f.write(json.dumps(row)+"\n")
        self.act()
        usage=self.summary()["usage"]
        self.assertEqual(usage["agents"],1)
        self.assertEqual(usage["children"]["total_tokens"],390)
        self.assertEqual(usage["total"]["total_tokens"],650)

    def test_wrong_parent_and_child_never_becomes_main(self):
        a=str(uuid.uuid4())
        self.turn("a")
        self.append(self.link(a),event("task_complete"))
        self.codex_worker(a,str(uuid.uuid4()))
        self.act()
        self.env["CODEX_THREAD_ID"]=a
        self.act(change_id="elsewhere")
        summary=self.summary()
        self.assertEqual(summary["tasks"],1)
        self.assertIsNone(summary["usage"]["total"]["total_tokens"])

    def claude_main(self, receipt=True):
        self.env["CLAUDE_CODE_SESSION_ID"]=self.sid
        self.log=self.root/".claude/projects/-ledger"/(self.sid+".jsonl")
        self.append(dict(type="user",uuid="u",promptId="p",message=dict(content="start")),
                    self.message("main", "call"))
        if receipt:
            self.append(self.receipt("call","a"))
        self.append(dict(type="system",subtype="stop_hook_summary"))
        self.children=self.log.with_suffix("")/"subagents"
        self.children.mkdir(parents=True)

    def message(self, ident, call=None):
        counts=dict(input_tokens=18, cache_read_input_tokens=10, cache_creation_input_tokens=2,
                    output_tokens=4)
        blocks=[dict(type="tool_use",id=call,name="Agent",input={})] if call else []
        return dict(type="assistant",message=dict(id=ident,content=blocks,usage=counts,
                    stop_reason="tool_use" if call else "end_turn"))

    def receipt(self, call, agent):
        return dict(type="user",message=dict(content=[dict(type="tool_result",tool_use_id=call)]),
                    toolUseResult=dict(agentId=agent,status="completed",totalTokens=34,
                                       usage=self.message("x")["message"]["usage"]))

    def side(self, agent, *messages):
        rows=[dict(type="user",uuid="u",promptId="p",message=dict(content=SECRET)),*messages]
        (self.children/("agent-"+agent+".jsonl")).write_text("".join(
            json.dumps(dict(r,sessionId=self.sid,agentId=agent,isSidechain=True))+"\n" for r in rows))

    def test_claude_nested_and_duplicate_receipt(self):
        self.claude_main()
        self.side("a",self.message("main"),self.message("a1","inner"),self.receipt("inner","b"),
                  self.message("a2"),self.message("a2"))
        self.side("b",self.message("b"),self.message("b"))
        self.side("unrelated",self.message("other"))
        self.act()
        report=self.act(playbook="metrics")["metrics"]
        usage=report["tasks"][0]["usage"]
        self.assertEqual(usage["agents"],2)
        self.assertEqual(usage["main"]["total_tokens"],34)
        self.assertEqual(usage["children"]["total_tokens"],102)
        self.assertEqual(usage["total"]["total_tokens"],136)
        self.assertEqual(usage["total"]["model_calls"],4)
        self.assertEqual(usage["total"]["cached_input_tokens"],40)

    def test_claude_receipt_only(self):
        self.claude_main()
        self.act()
        usage=self.summary()["usage"]
        self.assertEqual(usage["total"]["total_tokens"],68)
        self.assertIsNone(usage["children"]["model_calls"])
        self.assertIsNone(usage["total"]["peak_input"])

    def test_claude_delayed_metadata(self):
        self.claude_main(receipt=False)
        self.act()
        self.assertIsNone(self.summary()["usage"]["total"]["total_tokens"])
        self.side("a",self.message("a"))
        (self.children/"agent-a.meta.json").write_text(json.dumps(dict(toolUseId="call")))
        self.assertEqual(self.summary()["usage"]["total"]["total_tokens"],68)
        self.env["CLAUDE_CODE_AGENT_ID"]="a"
        self.act(change_id="worker")
        self.assertEqual(self.summary()["tasks"],1)

    def test_legacy_coverage_and_no_child(self):
        self.turn("a")
        self.append(event("task_complete"))
        self.act()
        usage=self.summary()["usage"]
        self.assertEqual(usage["children"]["total_tokens"],0)
        self.assertEqual(usage["total"],usage["main"])
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("ALTER TABLE turns DROP COLUMN child_status")
            db.execute("ALTER TABLE tasks DROP COLUMN change_key")
            db.execute("DROP TABLE agent_usage")
        summary=self.summary()
        self.assertEqual(summary["input_tokens"],120)
        self.assertEqual(summary["usage"]["legacy_turns"],1)
        self.assertIsNone(summary["usage"]["total"]["total_tokens"])

    def test_claude_worker_resume_does_not_rebill_first_prompt(self):
        self.claude_main()
        self.side("a",self.message("first"))
        self.act()
        self.append(dict(type="user",uuid="u2",promptId="new",message=dict(content="continue")),
                    self.message("next","call2"),self.receipt("call2","a"),
                    dict(type="system", subtype="stop_hook_summary"))
        with (self.children/"agent-a.jsonl").open("a") as f:
            for m in (dict(type="user",uuid="w",promptId="new",message=dict(content="more")),
                      self.message("second")):
                f.write(json.dumps(dict(m, sessionId=self.sid,agentId="a",isSidechain=True))+"\n")
        self.act()
        result=self.summary()
        self.assertEqual(result["interactions"],2)
        self.assertEqual(result["usage"]["agents"],1)
        self.assertEqual(result["usage"]["children"]["total_tokens"],68)

    def test_claude_inconsistent_receipt_does_not_fill_gap(self):
        self.claude_main(receipt=False)
        receipt=self.receipt("call","a")
        receipt["toolUseResult"]["totalTokens"]=777
        self.append(receipt)
        self.act()
        self.assertIsNone(self.summary()["usage"]["total"]["total_tokens"])
        outside=self.root/"external.jsonl"
        outside.write_text("not part of this session")
        (self.children/"agent-a.jsonl").symlink_to(outside)
        self.assertIsNone(self.summary()["usage"]["total"]["total_tokens"])

    def test_p4_only_child_cost_rises(self):
        with patch.dict(os.environ,self.env,clear=True):
            m=runpy.run_path(str(self.cli))
            now=int(time.time())
            with m["database"]() as db:
                for i in range(10):
                    sample=dict(turn=str(i), input=100, output=10,cached=50,calls=1,
                                complete=True, peak=100,peak_pct=10)
                    result=dict(playbook="feature",goal="verified",execution_mode="guided",next="done")
                    m["record"](db,"codex",self.sid,dict(self.facts,change_id=str(i)),result,
                                now-16*86400 if i<5 else now,sample)
                    db.execute("INSERT INTO agent_usage VALUES(?,?,?,?,?,?,?,?,?)",
                               (str(i),str(i),"log",1,20 if i<5 else 100,10,5,20,1))
        report=self.act(playbook="eval",learning=dict(action="metrics"))["metrics"]
        self.assertEqual(report["cohorts"][0]["signals"],["median_task_input"])
        self.assertEqual(report["summary"]["median_input"],100)
        self.assertEqual(report["summary"]["median_task_input"],200)

    def test_cloned_parent_history_not_counted_as_worker(self):
        agent = str(uuid.uuid4())
        self.turn("root")
        self.append(self.link(agent), event("task_complete"))
        child = self.codex_worker(agent,self.sid,root="root")
        rows = [json.loads(row) for row in child.read_text().splitlines()]
        rows[1] = event("task_started",turn_id="root",root_turn_id="root")
        child.write_text("".join(json.dumps(row)+"\n" for row in rows))
        self.act()
        self.assertEqual(self.summary()["usage"]["total"]["total_tokens"],260)

    def test_claude_native_fork_mixed_start(self):
        self.claude_main()
        rows = [dict(type="fork-context-ref", parentSessionId=self.sid, agentId="a")]
        mixed = dict(type="user", promptId="p", uuid="u2", message=dict(content=[
            dict(type="tool_result",tool_use_id="call"),dict(type="text",text=SECRET)]))
        for row in (self.message("main", "call"), mixed, self.message("own"), self.message("own")):
            rows.append(dict(row, sessionId=self.sid, agentId="a", isSidechain=True))
        path = self.children/"agent-a.jsonl"
        path.write_text("".join(json.dumps(row)+"\n" for row in rows))
        self.act()
        report = self.summary()
        self.assertEqual(report["interactions"], 1)
        self.assertEqual(report["usage"]["children"]["total_tokens"], 34)
        self.assertEqual(report["usage"]["total"]["total_tokens"], 68)

    def test_claude_wrong_fork_parent_never_billed(self):
        self.claude_main()
        self.side("a", self.message("own"))
        path = self.children/"agent-a.jsonl"
        header = dict(type="fork-context-ref", parentSessionId="different", agentId="a")
        path.write_text(json.dumps(header)+"\n"+path.read_text())
        self.act()
        self.assertIsNone(self.summary()["usage"]["total"]["total_tokens"])

    def test_task_notification_counts_usage_not_human_interaction(self):
        self.env["CLAUDE_CODE_SESSION_ID"] = self.sid
        self.log = self.root/".claude/projects/-ledger"/(self.sid+".jsonl")
        self.append(dict(type="user", uuid="p", message=dict(content="start")),
                    self.message("parent"),
                    dict(type="user", uuid="n1", turnOrigin="task_notification",
                         promptSource="system", message=dict(content="worker finished")),
                    self.message("synthesis"))
        self.act()
        report = self.summary()
        self.assertEqual(report["interactions"], 1)
        self.assertEqual(report["model_calls"], 2)
        self.assertEqual(report["input_tokens"], 60)
