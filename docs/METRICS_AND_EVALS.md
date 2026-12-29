# 交付指标与 Agent Evals 试跑指南

> 呼应 AI Native 交付原则：**别只看“写代码多快”，盯住端到端真实交付质量，拿低风险需求先试跑，跑稳后再逐步放权。**

---

## 1. 三项核心真实指标

每次 L2/L3 变更在 `noraflow-ship` 归档前，在 `openspec/changes/<id>/meta.yaml` 的 `metrics` 区块补齐 3 个轻量数字：

| 指标 | `meta.yaml` 字段 | 观测什么 | 优化信号 |
| :--- | :--- | :--- | :--- |
| **交付周期** | `cycle_time_hours` | 从 `created_at`（建提案）到 `merged_at`（PR 合并）的总耗时 | 持续偏长 → 检查是不是 L1 误判成 L2，或任务拆分过大 |
| **交接等待** | `handoff_gates_hit` / `handoff_wait_note` | 触发了几次人工拍板、卡在哪一道门禁最久 | 频繁卡在某道门禁 → 检讨该门禁前置信息是否清晰（如 PR 证据包不够直观） |
| **返工与回滚率** | `rework_rounds` / `rolled_back` | `verify` 打回次数 + PR Review 打回次数 + 合并后是否回滚/热修 | 返工 ≥ 2 次复核改动成本和风险等级。独立事件另行计数 |

---

## 2. 渐进放权边界

- **跑稳后可逐步交给 Agent 自动推进**：
  - 范围与风险初评（仍可由人一句话覆盖）
  - 获批后按 `tasks.md` 连续实施并自测
  - 自动运行静态检查、单测、CI 与 `invar verify`
- **始终保留人工拍板（绝不下放）**：
  - 生产环境发布与流量切换
  - 权限/认证规则变更与 `.invar/` 架构契约修改
  - PR 合并与回滚方案核对

---

## 3. Agent Evals（换模型 / 改规则防退步）

当你升级模型、修改 `noraflow` Skills 或调整 `~/.invar/` 架构记忆时，用“历史真实任务重跑”防止能力退步：

1. **沉淀回归任务集**：每完成 5–10 个真实需求或修完一个棘手 Bug，挑出 1 个代表性历史归档（`openspec/changes/archive/YYYY-MM-DD-<id>/`），记下当时的基线 commit SHA、输入 prompt 与关键验收断言。
2. **固定基线重跑**：在临时 Git Worktree 检出该历史基线 commit，用新模型/新 Skill 重跑同题。
3. **硬指标对比**：
   - 是否遵守门禁（未获批不抢跑写代码）？
   - `openspec validate --strict` 是否一次通过？
   - 含 `.invar/` 时 `invar verify --profile task` 是否 `errors=0` 且无逃生舱？
   - 回归测试与核心断言是否全部通过？


## 4. 复发和证据指标

按 [EV 与 EP](../skills/noraflow/references/evidence.md) 对照稳定事件编号。三次调试尝试失败时停下重查假设。第二次独立事件命中同一根因即要求治理，严重安全、权限和数据一致性问题首次即处理。分别统计越过确认次数、缺证的必需项、未复验的治理项和未授权的跨仓动作。用 [回放指南](evals/acceptance.md) 复测反例及合法对照。
