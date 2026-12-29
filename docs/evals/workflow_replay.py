"""Synthetic dialogue receipts only. No approvals or product results are issued."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "gate", Path(__file__).resolve().parents[2] / "skills/noraflow/gate.py"
)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class WorkflowReplay(unittest.TestCase):
    def step(self, expected, data, **update):
        result = gate.route(dict(data, **update))
        self.assertEqual(result["next"], expected, result)
        return result

    def test_jump_from_question_to_evidence(self):
        project = dict(project="lab", change_id="jump")
        task = dict(**project, original="跳跃顺一点", answers=["只调操作"],
                    terms=["操作时机", "空中轨迹", "动画过渡"],
                    options={"early": "rejected", "late": "pending"},
                    questions=["晚按窗口多长？"])
        self.step("ask", task)
        explanation = self.step("read", task, mode="explain", answer="土狼时间是什么？")
        self.assertEqual(explanation["context"]["options"], task["options"])
        self.assertEqual(self.step("ask", task)["ask"], task["questions"])
        demo = dict(level="D1", authorized=True, isolated=True)
        self.step("demo", task, mode="demo", demo=demo)
        task.update(questions=[], demo=dict(demo, tried=True), answer="看懂了")
        self.step("align", task)

        # Simulate an explicit choice, then a separate requirements confirmation.
        draft = dict(version="v1.0", scope="自然离台，含等号，仅一次", ids=["J-1"],
                     selections=["late"], parameters={"late": dict(value=100, unit="ms")})
        task.update(draft=draft, options={"late": "accepted", "early": "rejected"})
        self.step("align", task)
        task.update(acceptance=dict(**project, **draft, confirmed_by="fixture: confirm v1.0",
                                    authorization="implement"))
        self.step("prd", task)
        task.update(prd=dict(**project, **draft, ref="fixture/PRD-v1.0"))
        self.step("research", task)
        row = dict(**project, ids=draft["ids"], version=draft["version"], kind="local",
                   depth="R0", revision="fixture-r2", tests="test_late_press",
                   evidence="fixture/input.py jump", limits="discrete milliseconds")
        task.update(research=[row])
        self.step("approve-design", task)
        task.update(spec_approved=True, approval_project=project["project"],
                    approval_change_id=project["change_id"], approval_version=draft["version"],
                    design_approval="fixture: approve J-1 one-shot window and tasks")
        self.step("build", task)
        self.step("align", task, changed=True, proposed="边角修正")
        task["options"]["corner"] = "rejected"
        self.step("build", task)
        self.step("align", task, draft=dict(draft, selections=["late", "corner"]))

        # A separate, minimal consumer implementation. The HTML model cannot certify it.
        limit = task["prd"]["parameters"]["late"]["value"]

        def test_window(inclusive):
            return [ms for ms in [0, 80, 100, 101, 160] if ms < limit or (inclusive and ms == limit)]

        expected = [0, 80, 100]
        self.assertEqual(test_window(False), [0, 80])
        actual = test_window(True)
        self.assertEqual(actual, expected)
        evidence = dict(version=draft["version"], revision="fixture-r3",
                        required={key: "runtime" for key in draft["ids"]}, critical=draft["ids"])
        result = dict(id="J-1", version=draft["version"], revision="fixture-r3", kind="runtime",
                      environment="Python fixture", input="0/80/100/101/160 ms", status="pass",
                      expected=str(expected), actual=str(actual), proof="test_window(True)",
                      command="test_jump_from_question_to_evidence",
                      control=dict(failed=True, restored=True, signal="100 excluded",
                                   observed="100 excluded", proof="test_window(False)"))
        for rows in [[], [dict(result, origin="prototype")], [dict(result, origin="production",
                                                                    version="v0")]]:
            self.assertFalse(gate.proof(dict(evidence, rows=rows))["ready"])
        self.assertTrue(gate.proof(dict(evidence, rows=[dict(result, origin="production")]))["ready"])

    def test_release_reference_does_not_approve_feel(self):
        request = dict(original="拖动更有阻力感", questions=["拖动中还是松手后？"])
        self.step("ask", request)
        request.update(questions=[], answers=["只在释放后减速，不回弹"],
                       options={"drag": "rejected", "release": "accepted"},
                       proposed="common/release-motion / release-demo")
        self.step("align", request)
        check = dict(required={"UI-1": "manual"}, critical=[], revision="fixture")
        observation = dict(id="UI-1", kind="manual", origin="production", revision="fixture",
                           environment="desktop", command="drag", input="release",
                           expected="acceptable feel", actual="unconfirmed",
                           proof="position trace", status="pass")
        self.assertIn("human", gate.proof(dict(check, rows=[observation]))["blocked"]["UI-1"])

    def test_backend_research_merge(self):
        prompts = ["负载窗口？", "P95 目标？", "重复请求语义？", "超时？", "降级？", "观测信号？"]
        for n, question in enumerate(prompts):
            result = self.step("ask", dict(original="接口稳定一点", questions=prompts[n:]))
            self.assertEqual(result["ask"], [question])
        # Independent fixture limited to a confirmed retry behavior. No invented SLOs.
        identity = dict(project="lab", change_id="retry")
        draft = dict(version="v1", ids=["API-1"], scope="same key, one debit")
        task = dict(**identity, draft=draft,
                    acceptance=dict(**identity, **draft, confirmed_by="fixture", authorization="plan"),
                    prd=dict(**identity, **draft, ref="fixture/retry-v1"))
        local = dict(**identity, version="v1", ids=draft["ids"], revision="fixture-v2",
                     kind="local", depth="R0", tests="test_counterexample",
                     evidence="ledger: charge", limits="single writer")
        self.step("plan", task, research=[local])
        self.step("blocked", task, research=[dict(local, kind="offline", reason="no history",
                                                  sufficient=False)])
        upstream = dict(local, kind="upstream", depth="R1", source="fixture/ledger",
                        entry="retry.go Retry", architecture="single process", dependencies="none",
                        history="duplicate on timeout", license="fixture only", choice="wrap",
                        counterexample="two debits", verification="inject timeout")
        self.step("research", task, research=[dict(upstream, history="")])
        conflict = dict(upstream, conflicts=["retry may debit twice"])
        self.step("blocked", task, research=[local, conflict])
        resolved = dict(conflict, resolution="require idempotency key before retry")
        for records in [[resolved], [local, resolved]]:
            self.step("plan", task, research=records)
