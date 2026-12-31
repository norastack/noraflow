"""Replay structured turns against the same read-only gate used by all eight Skills."""

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "skills/noraflow/gate.py"
IDENTITY = dict(project="shop", change_id="tune-list")
DRAFT = dict(version="v2", scope="list:p95", ids=["AC-1", "AC-2"])
APPROVAL = dict(**IDENTITY, **DRAFT, confirmed_by="user turn 4 approved v2", authorization="plan")
PRD = dict(**IDENTITY, **DRAFT, ref="issue #9 revision 2")
COVERAGE = dict(**IDENTITY, version="v2", ids=DRAFT["ids"])
LOCAL = dict(
    **COVERAGE, kind="local", depth="R0", revision="abc", evidence="list.go:12",
    tests="list_test.go:42 concurrent retry", limits="single tenant",
)
UPSTREAM = dict(
    **COVERAGE, kind="upstream", depth="R1", source="repo", revision="v1.0",
    entry="path#fn", architecture="sync", dependencies="std", tests="test_retry",
    history="fix #1", license="MIT", choice="adapt", counterexample="partial failure",
    limits="same process", verification="inject timeout",
)
DECISION = dict(
    spec_approved=True, approval_version="v2", design_approval="user approved tasks for v2",
    approval_project=IDENTITY["project"], approval_change_id=IDENTITY["change_id"],
)
SCOPE = dict(
    scope_approval="user approved scope for v2", scope_approval_version="v2",
    scope_approval_project=IDENTITY["project"], scope_approval_change_id=IDENTITY["change_id"],
)
READY = dict(
    **IDENTITY, **DECISION, draft=DRAFT, acceptance=dict(APPROVAL, authorization="implement"),
    prd=PRD, research=[LOCAL],
)


class Intake(unittest.TestCase):
    def run_turn(self, expected, **facts):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            (repo / "list.txt").write_text("read only")
            p = subprocess.run(
                [sys.executable, "-B", GATE, "route"],
                cwd=repo,
                text=True,
                input=json.dumps(facts),
                capture_output=True,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(list(repo.iterdir()), [repo / "list.txt"])
            self.assertEqual((repo / "list.txt").read_text(), "read only")
            decision = json.loads(p.stdout)
            self.assertEqual(decision["next"], expected, facts)
            if self.trace:
                print(
                    json.dumps(
                        dict(turn=facts, reply=decision, calls=["gate.py route"], delta=[]),
                        ensure_ascii=False,
                    )
                )
            return decision

    trace = "--trace" in sys.argv

    def test_direct_and_resume(self):
        for via in ["L1 bug", "L2 API", "L3 migration", "build", "review fix", "claim", "resume"]:
            self.run_turn("align", via=via, stage="spec_approved", draft=DRAFT)
        self.run_turn("read", mode="read")
        self.run_turn(
            "mechanical",
            tier="L1",
            mechanical=dict(unique=True, exact=True, no_choice=True, invariant=True),
        )
        self.run_turn(
            "plan",
            tier="L1",
            plan_only=True,
            mechanical=dict(unique=True, exact=True, no_choice=True, invariant=True),
        )
        self.run_turn("align", tier="L1", mechanical=dict(unique=True, exact=True, no_choice=True))
        self.run_turn(
            "align", tier="L3", mechanical=dict(unique=True, exact=True, no_choice=True, invariant=True)
        )

    def test_handoff_shape_and_project_identity(self):
        valid = dict(READY, tier="L1")
        self.run_turn("align", **dict(valid, change_id="new"))
        self.run_turn("align", **dict(valid, project="other"))
        self.run_turn("align", draft=DRAFT, acceptance=None)
        self.run_turn("align", draft=dict(DRAFT, ids=[{"malformed": "id"}]))
        self.run_turn("blocked", questions="one question")
        self.run_turn("blocked", **dict(valid, plan_only="true"))
        self.run_turn("research", **dict(valid, research=[None]))
        self.run_turn("build", **valid)

    def test_follow_up_and_demo(self):
        context = dict(
            questions=["允许晚按多少毫秒？", "保持动画吗？"],
            answers=["按早了不触发"], options={"early": "rejected", "late": "pending"},
        )
        explanation = self.run_turn("read", mode="explain", answer="土狼时间是什么？", **context)
        for key in context:
            self.assertEqual(explanation["context"][key], context[key])
        self.assertEqual(self.run_turn("ask", **context)["ask"], context["questions"][:1])
        d1 = dict(level="D1", authorized=True, isolated=True)
        for patch in [
            dict(authorized=False), dict(authorized="true"), dict(isolated=False),
            dict(real_resources=True), dict(level="D0"), dict(level="D2"), dict(level="D3"),
        ]:
            self.run_turn("read", **READY, mode="demo", demo=dict(d1, **patch))
        self.run_turn("read", **READY, mode="demo", demo=d1, read_only=True)
        self.run_turn("demo", mode="demo", demo=d1)
        d2 = dict(d1, level="D2", budget_approved=True)
        self.run_turn("demo", mode="demo", demo=d2)
        d3 = dict(
            d2, level="D3", real_resources=True, scope_approved=True, resources_approved=True,
        )
        self.run_turn("read", mode="demo", demo=d3)
        self.run_turn("read", mode="demo", demo=dict(d3, real_resources="false", data_approved=True))
        self.run_turn("demo", mode="demo", demo=dict(d3, data_approved=True))
        self.run_turn("align", demo=dict(d1, tried=True), answer="看懂了")

    def test_selection_is_independent(self):
        selection = dict(selections=["late"], parameters={"late": {"value": 100, "unit": "ms"}})
        accepted = dict(
            READY, options={"early": "rejected", "late": "accepted"},
            draft=dict(DRAFT, **selection), prd=dict(PRD, **selection),
            acceptance=dict(READY["acceptance"], **selection),
        )
        for status in ["pending", "deferred", "rejected"]:
            self.run_turn("align", **dict(accepted, options={"late": status}))
        changed = dict(selection, parameters={"late": {"value": 120, "unit": "ms"}})
        self.run_turn("align", **dict(accepted, draft=dict(DRAFT, **changed)))
        self.run_turn("prd", **dict(accepted, prd=dict(PRD, **changed)))
        unit = {"late": {"value": 1, "unit": "ms"}}
        invalid = {"late": {"value": True, "unit": "ms"}}
        self.run_turn(
            "align", **dict(
                accepted, draft=dict(accepted["draft"], parameters=unit),
                acceptance=dict(accepted["acceptance"], parameters=invalid),
                prd=dict(accepted["prd"], parameters=unit),
            )
        )
        self.run_turn("build", **accepted)

    def test_demo_respects_recorded_limit(self):
        demo = dict(level="D1", authorized=True, isolated=True)
        for cap in ("plan", "prd"):
            with self.subTest(cap=cap):
                self.run_turn("read", mode="demo", demo=demo, acceptance=dict(APPROVAL, authorization=cap))
        self.run_turn("demo", mode="demo", demo=demo, **READY)

    def test_invalid_authorization_cannot_enable_writes(self):
        invalid = dict(APPROVAL, authorization="readonly")
        mechanical = dict(unique=True, exact=True, no_choice=True, invariant=True)
        with self.subTest(mode="work"):
            self.run_turn("blocked", tier="L1", acceptance=invalid, mechanical=mechanical)
        with self.subTest(mode="demo"):
            self.run_turn("blocked", mode="demo", acceptance=invalid,
                          demo=dict(level="D1", authorized=True, isolated=True))

    def test_terminal_stage_and_pending_recovery(self):
        for stage in ("archived", "abandoned"):
            with self.subTest(stage=stage):
                self.run_turn("blocked", **READY, stage=stage)
                self.run_turn("blocked", **READY, stage=stage, mode="demo",
                              demo=dict(level="D1", authorized=True, isolated=True))
                self.run_turn("read", **READY, stage=stage, mode="read")
        pending = ["是否允许变更权限？"]
        resumed = dict(READY, acceptance=dict(READY["acceptance"], pending=pending))
        self.assertEqual(self.run_turn("ask", **resumed, questions=[])["ask"], pending)
        self.assertEqual(self.run_turn("read", **resumed, mode="explain", questions=[])["context"]["questions"], pending)
        self.run_turn("build", **READY, questions=[], stage="implementing")

    def test_criteria_conflict_on_same_version(self):
        criteria = {"AC-1": {"limit": 1}, "AC-2": "保留权限"}
        task = dict(READY, criteria=criteria)
        for field in ("draft", "acceptance", "prd"):
            task[field] = dict(task[field], criteria=criteria)
        conflict = {**criteria, "AC-2": "允许越权"}
        for field in ("draft", "acceptance", "prd"):
            with self.subTest(field=field):
                self.run_turn("align", **dict(task, **{field: dict(task[field], criteria=conflict)}))
        self.run_turn("align", **dict(task, criteria=conflict))
        self.run_turn("align", **dict(task, criteria={**criteria, "AC-1": {"limit": True}}))
        self.run_turn("align", **dict(READY, criteria={"AC-1": "缺失权限约束"}))
        self.run_turn("build", **task)

    def test_published_example_and_history(self):
        guide = (GATE.parent / "references/acceptance.md").read_text()
        example = json.loads(guide.split("```json\n", 1)[1].split("```", 1)[0])
        self.run_turn("plan", **example)
        self.run_turn("align", **dict(example, options={"late": "rejected"}))
        # Old receipts are readable. Missing new fields cannot authorize build.
        legacy = dict(draft=DRAFT, acceptance=dict(DRAFT, confirmed_by="old", authorization="plan"))
        self.run_turn("align", **legacy)
        legacy["acceptance"].update(answers=["保留排序"], pending=["并发规模？"])
        context = self.run_turn("read", mode="explain", **legacy)["context"]
        self.assertEqual(context["answers"], ["保留排序"])
        self.assertEqual(context["questions"], ["并发规模？"])
        restored = self.run_turn("read", mode="explain", answers=[], **legacy)
        self.assertEqual(restored["context"]["answers"], ["保留排序"])
        resumed = self.run_turn("ask", answers=["并发 10", "保留排序", "并发 10"], **legacy)
        self.assertEqual(resumed["context"]["answers"], ["保留排序", "并发 10"])

    def test_all_routes_stop_at_first_gap(self):
        for via in [p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")] + [
            "historical resume", "review to repair",
        ]:
            self.run_turn("prd", **dict(READY, via=via, prd=None))
        for key in ["project", "change_id", "version"]:
            self.run_turn("align", **dict(READY, acceptance=dict(READY["acceptance"], **{key: "old"})))
            self.run_turn("prd", **dict(READY, prd=dict(PRD, **{key: "old"})))
            self.run_turn("research", **dict(READY, research=[dict(LOCAL, **{key: "old"})]))
            self.run_turn("approve-design", **dict(READY, **{"approval_" + key: "old"}))
        self.run_turn("prd", **dict(READY, prd=dict(PRD, ref="")))
        self.run_turn("prd", **dict(READY, acceptance=dict(APPROVAL, authorization="prd")))
        self.run_turn("prd", **READY, prd_only=True)
        self.run_turn("plan", **READY, plan_only=True)
        self.run_turn("read", **READY, read_only=True)
        self.run_turn("blocked", **READY, mode="readonly-typo")
        self.run_turn("build", **READY)
        mechanical = dict(unique=True, exact=True, no_choice=True, invariant=True)
        self.run_turn("align", tier="L1", mechanical=mechanical, impacts=["permissions"])
        self.run_turn("align", tier="L1", mechanical=mechanical, prd_only=True)

    def test_production_research(self):
        def replay(expected, *records):
            self.run_turn(expected, **dict(READY, research=list(records)))

        replay("research", dict(LOCAL, tests=""))
        replay("research", LOCAL, dict(UPSTREAM, revision=""))
        replay("research", LOCAL, dict(UPSTREAM, version=None, critical_unknowns=["timeout"]))
        replay("blocked", dict(LOCAL, critical_unknowns=["timeout"]))
        conflict = dict(UPSTREAM, conflicts=["retry may duplicate"])
        replay("blocked", conflict)
        replay("build", dict(conflict, resolution="disabled non-idempotent retry"))
        r2 = dict(UPSTREAM, depth="R2")
        replay("research", r2)
        r2.update(comparison="two libraries")
        replay("build", r2)
        r3 = dict(r2, depth="R3")
        replay("research", r3)
        r3.update(failure_model="timeout", compatibility="v1", isolation="fake", rollback="flag")
        replay("build", r3)
        offline = dict(r3, kind="offline", reason="no network", sufficient=True, evidence="local copy")
        replay("research", dict(offline, rollback=""))
        replay("build", offline)

    def test_impact_cannot_downgrade_risk_or_skip_scope(self):
        mechanical = dict(unique=True, exact=True, no_choice=True, invariant=True)
        task = dict(READY, tier="L1", mechanical=mechanical)
        for impact in ("permissions", "auth", "architecture", "db_migration", "breaking_compatibility",
                       ".invar", "direct_dependency"):
            with self.subTest(impact=impact):
                result = self.run_turn("blocked", **task, impacts=[impact])
                self.assertIn("L3", result["reason"])
        self.run_turn("blocked", **dict(task, tier="L2", impacts=["DB migration"]))
        high = dict(task, tier="L3", impacts=["permissions"])
        for patch in (dict(), dict(plan_only=True), dict(scope_approval="old", approval_version="old")):
            result = self.run_turn("approve-scope", **dict(high, **patch))
            self.assertIn("scope", result["reason"])
        high.update(SCOPE)
        self.run_turn("plan", **high, plan_only=True)
        self.run_turn("approve-design", **high)
        self.run_turn("build", **high, rollback_approval="revert")

    def test_scope_approval_cannot_renew_design(self):
        previous = dict(
            READY, tier="L3", approval_version="v1", scope_approval_version="v1",
            scope_approval="prior scope", design_approval="prior design", rollback_approval="prior plan",
        )
        # Updating only the old shared revision used to revive stale design and rollback.
        with self.subTest(case="legacy shared approval"):
            legacy = dict(previous, approval_version="v2", scope_approval="v2 scope only")
            self.run_turn("approve-scope", **legacy)
        for key in ("scope_approval_version", "scope_approval_project", "scope_approval_change_id"):
            with self.subTest(field=key):
                invalid = dict(READY, **SCOPE, tier="L3", rollback_approval="revert")
                invalid[key] = "stale"
                self.run_turn("approve-scope", **invalid)
        result = self.run_turn("approve-scope", **previous)
        self.assertTrue(
            {"spec_approved", "design_approval", "rollback_approval", "approval_version",
             "approval_project", "approval_change_id"} <= set(result["clear"])
        )
        refreshed = dict(previous, **SCOPE)
        self.run_turn("approve-design", **refreshed)
        refreshed.update(DECISION, rollback_approval="current plan")
        self.run_turn("build", **refreshed)

    def test_multi_agent_revision_conflict(self):
        newer = dict(UPSTREAM, revision="v2.0")
        mismatched = dict(UPSTREAM, target_revision="v2.0")
        self.run_turn("research", **dict(READY, research=[mismatched]))
        self.run_turn("blocked", **dict(READY, research=[UPSTREAM, newer]))
        resolution = dict(newer, conflicts=["v1 vs v2"], resolution="consumer pinned to v2")
        self.run_turn("blocked", **dict(READY, research=[UPSTREAM, resolution]))
        resolution["resolved_revisions"] = ["v1.0", "v2.0"]
        for records in ([UPSTREAM, resolution], [resolution, UPSTREAM]):
            self.run_turn("build", **dict(READY, research=records))
        third = dict(UPSTREAM, revision="v3.0")
        self.run_turn("blocked", **dict(READY, research=[UPSTREAM, resolution, third]))
        reviewed = dict(resolution, resolved_revisions=["v1.0", "v2.0", "v3.0"])
        self.run_turn("build", **dict(READY, research=[UPSTREAM, reviewed, third]))
        split = [dict(UPSTREAM, ids=["AC-1"]), dict(newer, ids=["AC-2"])]
        self.run_turn("build", **dict(READY, research=split))

    def test_interaction(self):
        facts = dict(
            original="弹窗要更有阻力感",
            plain="拖动费力或松手后逐渐停下",
            terms=["位移映射", "释放缓动", "阻尼"],
            facts=["ui.go:12 拖动跟手"],
            questions=["拖动时还是松手后？", "要回弹吗？"],
        )
        self.assertEqual(self.run_turn("ask", **facts)["ask"], facts["questions"][:1])
        facts.update(
            answer="松手后，要减速但不回弹",
            questions=[],
            draft=dict(version="v2", scope="ui:release", ids=["UI-1"]),
            prompt="保持拖动映射，释放后连续减速，位移记录不越过终点",
        )
        self.assertIn("不越过终点", self.run_turn("align", **facts)["draft"]["prompt"])
        q = ["允许超卖吗？", "如何降级？", "重试上限？"]
        self.assertEqual(self.run_turn("ask", questions=q)["ask"], q[:1])
        self.assertEqual(self.run_turn("ask", questions=q[1:])["ask"], q[1:2])
        self.assertEqual(self.run_turn("ask", questions=q, batch_requested=True)["ask"], q)

    def test_revision_and_research(self):
        facts = dict(
            original="接口有点慢，帮我优化",
            facts=["list.go:12 鉴权、游标分页"],
            baseline="未知",
            proposed="同一快照、并发和窗口比较 P95 与错误率",
            questions=["服务端响应还是页面渲染？"],
        )
        self.run_turn("ask", **facts)
        facts.update(
            questions=[],
            answer="服务端响应",
            draft=DRAFT,
            goal="同一数据量下更快完成列表请求",
            non_goals="不改页面",
            inferred="原排序与旧客户端兼容",
            baseline="未知，先测量",
            criteria={
                "AC-1": "常用筛选下相同窗口对照 P95，目标待确认",
                "AC-2": "保留分页次序和权限，对照空结果、非法游标、超时和越权请求",
            },
        )
        self.run_turn("align", **facts)
        self.run_turn("align", **facts, acceptance=dict(APPROVAL, version="v1"))
        facts.update(
            answer="基线 400ms，目标从 350ms 修改到 300ms",
            baseline="400ms",
            criteria={**facts["criteria"], "AC-1": "同一条件 P95 不超过 300ms"},
        )
        self.assertIn("300ms", self.run_turn("align", **facts)["draft"]["criteria"]["AC-1"])
        facts.update(IDENTITY, acceptance=APPROVAL)
        self.run_turn("prd", **facts)
        facts.update(prd=PRD)
        self.run_turn("research", **facts)
        self.run_turn(
            "research", **facts, research=dict(**COVERAGE, kind="upstream", source="link alone")
        )
        self.run_turn("blocked", **facts, research=dict(**COVERAGE, kind="offline", reason="forbidden"))
        self.run_turn(
            "plan",
            **facts,
            research=dict(
                LOCAL,
                kind="offline",
                reason="forbidden",
                evidence="local tests",
                limits="no remote",
                sufficient=True,
            ),
        )
        self.run_turn("research", **facts, research=dict(LOCAL, version="v1"))
        self.run_turn("research", **facts, research=[dict(LOCAL, ids=["AC-1"])])
        self.run_turn("plan", **facts, research=[LOCAL])
        self.run_turn("plan", **facts, research=[dict(kind="offline", version="v1"), LOCAL])
        remote = UPSTREAM
        self.run_turn("plan", **facts, research=remote, spec_approved=True)
        facts.update(acceptance=dict(APPROVAL, authorization="implement"), research=remote)
        self.run_turn("approve-design", **facts, tier="L2")
        decision = DECISION
        self.run_turn("approve-design", **facts, tier="L2", spec_approved=True)
        self.run_turn("approve-design", **facts, tier="L2", **dict(decision, approval_version="v1"))
        self.run_turn("approve-design", **facts, tier="L2", **dict(decision, design_approval=""))
        self.run_turn("build", **facts, tier="L2", **decision)
        self.run_turn("approve-scope", **facts, risk_level="L3", **decision)
        self.run_turn("blocked", **facts, risk_level="L3", tier="L1", **decision)
        self.run_turn("approve-scope", **facts, tier="L3", spec_approved=True)
        self.run_turn(
            "build",
            **facts,
            tier="L3",
            **decision,
            **SCOPE,
            rollback_approval="3",
        )
        self.run_turn("plan", **facts, tier="L1", plan_only=True)
        self.run_turn("build", **facts, tier="L1")
        self.run_turn("align", **facts, tier="L1", changed=True)

    def test_draft_migration_preserves_other_work(self):
        guide = (ROOT / "skills/noraflow-build/references/tdd-worktree-and-invar.md").read_text()
        self.assertNotIn("rm -rf openspec", guide)
        self.assertNotIn('mv "openspec/', guide)
        self.assertIn("copy_draft.py", guide)
        helper = ROOT / "skills/noraflow-build/copy_draft.py"
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "origin"
            target = Path(tmp) / "linked"
            subprocess.run(["git", "init", "-q", repo], check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=T",
                    "-c",
                    "user.email=t@example.org",
                    "commit",
                    "--allow-empty",
                    "-qm",
                    "base",
                ],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "worktree", "add", "-q", "--detach", target, "HEAD"], cwd=repo, check=True
            )
            for root in (repo, target):
                (root / "openspec/changes").mkdir(parents=True)
            changes = repo / "openspec/changes"
            src = changes / "active"
            src.mkdir()
            (src / "tasks.md").write_text("draft")
            (changes / "unrelated").write_text("keep")

            def copy(name):
                return subprocess.run(
                    [sys.executable, "-B", helper, target, name], cwd=repo, capture_output=True
                )

            self.assertEqual(copy("active").returncode, 0)
            dst = target / "openspec/changes/active/tasks.md"
            self.assertEqual(dst.read_text(), "draft")
            dst.write_text("new work")
            self.assertNotEqual(copy("active").returncode, 0)
            self.assertEqual(dst.read_text(), "new work")
            self.assertNotEqual(copy("../active").returncode, 0)
            (changes / "alias").symlink_to(src)
            self.assertNotEqual(copy("alias").returncode, 0)
            self.assertEqual((src / "tasks.md").read_text(), "draft")
            self.assertEqual((changes / "unrelated").read_text(), "keep")
            self.assertFalse((target / "openspec/changes/unrelated").exists())

    def test_standalone_research_uses_documented_candidate_without_writes(self):
        self.run_turn("read", mode="read", goal="调研 SQL 连接管理")
        guide = GATE.parent / "references/routing.md"
        for entry in [
            GATE.parent / "SKILL.md", guide.with_name("research.md"), guide.with_name("evidence.md"),
        ]:
            self.assertIn("routing.md", entry.read_text())
        example = json.loads(guide.read_text().split("```json", 1)[1].split("```", 1)[0])
        with tempfile.TemporaryDirectory() as folder:
            for change, expected in [
                ({}, "gobase"),
                (dict(domain="wiring", binding="gobase"), "gobase/invar"),
                (dict(domain="boundary", binding="gobase"), "gobase/.invar"),
                (dict(consumers=["solo"]), "project/internal"),
            ]:
                output = subprocess.check_output(
                    [sys.executable, "-B", GATE, "candidate"], cwd=folder,
                    input=json.dumps({**example, **change}), text=True,
                )
                result = json.loads(output)
                self.assertEqual((result["target"], result["next"]), (expected, "propose"))
                self.assertEqual(list(Path(folder).iterdir()), [])

    def test_all_entry_points(self):
        entries = sorted((ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(entries), 8)
        shared = GATE.parent / "references/execution.md"
        for skill in entries:
            body = skill.read_text()
            refs = re.findall(r"\]\(([^)]+execution\.md)\)", body[:1500])
            self.assertEqual([(skill.parent / ref).resolve() for ref in refs], [shared], skill)
            self.assertIn("workflow.py", body[:1500], skill)
            self.assertNotIn("2–4", body)
        protocol = shared.read_text()
        for name in ("acceptance.md", "evidence.md", "engineering.md", "teams.md"):
            self.assertIn(f"]({name})", protocol)
            self.assertTrue((shared.parent/name).is_file())
        for check in ("gate.py route", "gate.py proof", "gate.py incidents", "workdir"):
            self.assertIn(check, protocol)

    def test_skill_references_resolve(self):
        for page in (ROOT / "skills").rglob("*.md"):
            for ref in re.findall(r"\]\(([^)]+)\)", page.read_text()):
                if "://" in ref or ref.startswith(("<", "#")):
                    continue
                target = (page.parent / ref.split("#")[0]).resolve()
                self.assertTrue(target.is_relative_to(ROOT) and target.is_file(), (page,ref))

    def test_optional_feishu_handoff(self):
        guide = ROOT / "skills/noraflow-prd/references/feishu.md"
        for stage in ("prd","spec","build","ship"):
            entry = ROOT / "skills" / ("noraflow-" + stage) / "SKILL.md"
            links = re.findall(r"\]\(([^)]+feishu\.md)\)", entry.read_text())
            self.assertIn(guide, [(entry.parent / link).resolve() for link in links])
            self.assertNotIn("lark-cli base +", entry.read_text())
        self.assertIn("lark-cli base +record-batch-update", guide.read_text())

    def test_no_repeated_policy_paragraphs_in_entries(self):
        result = json.loads(subprocess.check_output([
            sys.executable, "-B", GATE.parent/"workflow.py", "--repo", ROOT,
            "--json", json.dumps(dict(playbook="no-prose", learning={"paths":[
                str(s.relative_to(ROOT)) for s in (ROOT/"skills").glob("*/SKILL.md")
            ]})),
        ], text=True))
        repeated = [(c["location"], c["duplicate"]) for c in result["learning"]["claims"].values()
                    if c["duplicate"] and any(token in c["claim"] for token in
                        ("gate.py", "workflow.py", "workdir", "references/engineering.md", "Major"))]
        self.assertEqual(repeated, [], "move repeated policy to a shared reference")


def load_tests(loader, tests, pattern):
    """Keep executable examples in the existing intake suite and trace structured turns only."""
    if not Intake.trace:
        for name in ("demo_replay", "workflow_replay", "orchestration_replay", "engineering_replay", "learning_replay", "metrics_replay", "adaptive_replay"):
            spec = importlib.util.spec_from_file_location(name, ROOT / "docs/evals" / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            tests.addTests(loader.loadTestsFromModule(module))
    return tests


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
