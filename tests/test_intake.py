"""Replay structured turns against the same read-only gate used by all eight Skills."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "skills/noraflow/gate.py"
DRAFT = dict(version="v2", scope="list:p95", ids=["AC-1", "AC-2"])
APPROVAL = dict(**DRAFT, confirmed_by="user turn 4 approved v2", authorization="plan")
COVERAGE = dict(version="v2", ids=DRAFT["ids"])
LOCAL = dict(**COVERAGE, kind="local", evidence="list_test.go:42 concurrent retry")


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
        valid = dict(
            acceptance=dict(APPROVAL, authorization="implement", change_id="old"),
            draft=DRAFT,
            change_id="new",
            research=[LOCAL],
            tier="L1",
        )
        self.run_turn("align", **valid)
        self.run_turn("align", draft=DRAFT, acceptance=None)
        self.run_turn("align", draft=dict(DRAFT, ids=[{"malformed": "id"}]))
        self.run_turn("blocked", questions="one question")
        self.run_turn("blocked", **dict(valid, change_id="old", plan_only="true"))
        self.run_turn("research", **dict(valid, change_id="old", research=[None]))
        self.run_turn("build", **dict(valid, change_id="old"))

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
        facts.update(acceptance=APPROVAL)
        self.run_turn("research", **facts)
        self.run_turn(
            "research", **facts, research=dict(**COVERAGE, kind="upstream", source="link alone")
        )
        self.run_turn("blocked", **facts, research=dict(**COVERAGE, kind="offline", reason="forbidden"))
        self.run_turn(
            "plan",
            **facts,
            research=dict(
                **COVERAGE,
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
        remote = dict(
            **COVERAGE,
            kind="upstream",
            source="repo@tag:path#fn",
            tests="test",
            history="fix",
            choice="adapt",
            counterexample="partial failure",
            limits="same process",
        )
        self.run_turn("plan", **facts, research=remote, spec_approved=True)
        facts.update(acceptance=dict(APPROVAL, authorization="implement"), research=remote)
        self.run_turn("approve-design", **facts, tier="L2")
        decision = dict(
            spec_approved=True, approval_version="v2", design_approval="user approved tasks for v2"
        )
        self.run_turn("approve-design", **facts, tier="L2", spec_approved=True)
        self.run_turn("approve-design", **facts, tier="L2", **dict(decision, approval_version="v1"))
        self.run_turn("approve-design", **facts, tier="L2", **dict(decision, design_approval=""))
        self.run_turn("build", **facts, tier="L2", **decision)
        self.run_turn("approve-design", **facts, risk_level="L3", **decision)
        self.run_turn("blocked", **facts, risk_level="L3", tier="L1", **decision)
        self.run_turn("approve-design", **facts, tier="L3", spec_approved=True)
        self.run_turn(
            "build",
            **facts,
            tier="L3",
            spec_approved=True,
            approval_version="v2",
            scope_approval="1",
            design_approval="2",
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

    def test_all_entry_points(self):
        entries = sorted((ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(entries), 8)
        for skill in entries:
            body = skill.read_text()
            self.assertIn("acceptance.md", body[:1500], skill)
            self.assertIn("gate.py route", body[:1500], skill)
            self.assertNotIn("2–4", body)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
