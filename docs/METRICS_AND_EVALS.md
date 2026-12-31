# 交付指标与 Agent Evals 试跑指南

> 呼应 AI Native 交付原则：**别只看“写代码多快”，盯住端到端真实交付质量，拿低风险需求先试跑，跑稳后再逐步放权。**

---

## 自动采集日常研发指标

在 Codex 或 Claude Code 中照常使用 NoraFlow。可直接说“看最近两周的研发指标，找出最值得复盘的环节”。入口的生产 CLI 在本机启用后自动观察各次判定，覆盖原生阶段直调。无需常驻进程，不改客户端 Hook 或信任设置。只调用 Python 的 plan 函数不会写入，CI、独立学习任务、指标查询、解释和显式关闭的回放不采集。

在实际安装的 NoraFlow 根目录管理，Codex 和 Claude Code 共用同一检出时启用一次即可。也可以用安装目录下的绝对脚本路径。

```bash
python3 -I -B skills/noraflow/metrics.py status
python3 -I -B skills/noraflow/metrics.py enable
python3 -I -B skills/noraflow/metrics.py report --days 14
python3 -I -B skills/noraflow/metrics.py report --client claude --project example
python3 -I -B skills/noraflow/metrics.py report --project example --change-id example-17
python3 -I -B skills/noraflow/metrics.py report --details
python3 -I -B skills/noraflow/metrics.py disable
```

最后一条关闭后续采集并保留本机统计。仅在明确要求清空时使用 `metrics.py purge --yes`，不会删除客户端会话。单次禁用用 NORAFLOW_METRICS=off，或传 metrics_off=true。启用标志绑定实际 Skill 目录，移动安装后重新启用。脚本读取当前用户的 XDG_STATE_HOME，默认在 ~/.local/state/noraflow/metrics/ 保存 SQLite 数据和启用标志。目录 0700，数据库 0600。测试使用独立 NORAFLOW_METRICS_DIR。清理在打开指标库时执行，删除最后一次活动早于 90 天的任务，停用后没有定时清理进程。

### 查看主 Agent、子 Agent 和总量

日常用 `$noraflow 看这个任务主 Agent 和各子 Agent 的上下文消耗，给出合计` 或 `/noraflow 看最近两周多 Agent 的用量`。传 project 和 change_id 过滤一个变更，跨版本保留分开的任务行。回看更早的任务可调整 days。示例：

```bash
python3 -B skills/noraflow/workflow.py --json '{"playbook":"metrics","project":"example","change_id":"example-17"}'
```

默认 summary.usage 提供 main、children 和 total。原 summary 平铺用量仍按主会话计算，不要再与 total 相加。传 details=true 或指定变更可在 tasks[].usage.workers 查看匿名工作者、来源和用量。输入包括缓存，输出包括宿主已计入的推理，total_tokens 只加 input_tokens 与 output_tokens。peak_input 取单次请求最大输入，不叠加不同请求的峰值。子任务调用不增加用户交互、返工或交付次数。

| 状态 | 解释 |
|---|---|
| complete | 当前范围主子记录齐备。未发现子任务的已观察轮次，子项为零 |
| pending | 主任务或工作者尚未结束，数字仍可能增长。结束后再次查询会尝试补齐 |
| partial | 旧记录、缺日志、无法归属或无法验证。缺少分项时最终合计为空，observed_tokens 仅为已观测小计 |
| empty | 当前过滤范围无记录 |

- Codex 仅沿当前主轮次关联的子线程核对父线程与根轮次。只取本次新增请求，排除复用旧线程重放的累计值以及继承的主会话历史。
- Claude Code 根据 Agent 或 Task 工具调用、回执及本会话的子线程元数据定位明细。按 promptId 区分复用，按请求标识合并分片，主记录和子记录共用去重集合。子明细存在时不加回执。仅有已完成且总量自洽的回执时可报告总量，此时无法还原的请求数和峰值为 null。
- 嵌套工作者沿已验证的关联递归归入根任务。重复查询替换同轮快照。无法建立关联的外部会话不会按时间或目录猜测并入。宿主未输出任何委派标记的工作者无法发现。记录仅描述本地可观测用量，并非服务商账单。
- 旧库在首次访问时增加匿名子任务表和覆盖字段。已封存的历史轮次不倒查，缺少子任务信息时计入 legacy_turns。旧任务没有变更过滤键时可在项目报表中查看。现有停用、保留和清理规则同样适用。

### 统计口径

| 指标 | 采集与限制 |
|---|---|
| 输入、输出和缓存 | 主会话每次推理的输入相加，含缓存读取。Claude Code 把基础输入、缓存创建和缓存读取相加。Codex 取 last_token_usage 并用同轮累计计数去重。缓存读取是输入子集，不再加一次。输出不重复累计推理明细。数字不是账单 |
| 上下文压力 | 单次输入最大值 max_input、各任务峰值中位数 median_peak。宿主返回窗口大小时另算峰值占比 max_context_pct。它是输入占用的近似值 |
| 用户交互 | 每个有实际判定的主会话轮次计一次。重复工具调用不增加次数。另统计进入澄清、审批或请求外部权限的次数 decision_stops。没有执行入口的对话、未经过入口的工具与独立工作者不计入主会话用量 |
| 返工 | 在授权范围进入 debug 的修复周期算一轮，重复报告合并，到下一次 verify 或验收通过后才可开启下一轮。同一任务有返工即计入返工率分子 |
| 交付质量 | 已观察明确本地验收结论的任务为分母，分别报告首次通过、当前验证通过及返工率。证据失效后不沿用通过。未执行验证的只读任务不进入分母。merged_tasks 要求观测到通过且明确已合并。回滚率只计显式提供 rolled_back 布尔事实的任务，不能从模板默认值推断 |

以客户端、项目、change_id 和已确认版本识别任务，跨轮沿用同一标识。没有变更编号时仅做当轮临时归属，无法可靠区分的共享轮次排除用量。跨客户端接手同一变更时两端是不同的观察样本。临时身份不能推断跨会话连续性。缺失的用量或分母返回 null，结合 measured_tasks、cache_tasks、interaction_tasks、unmatched_tasks、pending_turns 和 checked_tasks 阅读。

只在本机定位已调用入口的会话和明确关联的子任务，读取事件类型、轮次和用量。主会话当前轮的完整结果可能在最后一次命令后才到达，下一次调用或查询会尝试补齐。未完成记录暂留会话 UUID 与偏移用于补读，完成后清除 UUID。项目、任务和轮次使用摘要，保留阶段、风险、时间、技能版本和数值，不存对话正文、代码、原始参数、命令或密钥。没有授权读取其他未登记历史。宿主版本不支持、关闭会话持久化或数据损坏时可能没有用量。采集失败不影响研发判定。

### P4 复盘

P4 同时观察主会话 median_input 和主子合计 median_task_input。合计趋势仅纳入已结算且覆盖完整的任务，并在有子任务时启用。按最后活动时间划分连续两个窗口，每窗默认 14 天，可指定 1 到 45 天。按项目、客户端、主任务、风险和首次执行模式分组，显示各窗口的工作流版本摘要。每项在两窗各有至少 5 个可用任务才比较。未完成轮次不参与输入趋势，不对未分配项目生成趋势。输入或用户交互中位数升高至少 20% 且至少 1 个单位，返工率升高或通过率下降至少 10 个百分点时，交给 Reflect 生成待验证假设。阈值是调查提示，不是 CI 门禁。任务完成时提示当前异常；综合复盘和 metrics / Eval 的 metrics 操作可查看窗口建议。

```bash
python3 -B skills/noraflow/workflow.py --json '{"playbook":"metrics","days":14}'
python3 -B skills/noraflow/workflow.py --json '{"playbook":"eval","learning":{"action":"metrics"}}'
```

只根据观察结果选择改善对象。例如输入偏高先清点重复加载，交互偏高先核实用户是否在澄清新要求，复发返工先按 Correct 确认独立事件。若要改规则，先用同任务同模型的对照、无关负对照和质量检查做正式 Eval。不可用省 Token 作为跳过授权或验证的理由。自动采集不调用额外模型、不修改技能、不产生外部写入。

## 1. 既有归档指标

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

## 5. 在本地复算 P4

从 NoraFlow 根目录执行。下面只重算已保存的脱敏样本，不调用模型、不写入工作区。

```bash
python3 -B skills/noraflow/workflow.py < docs/evals/p4/classification.json
python3 -B skills/noraflow/workflow.py < docs/evals/p4/instructions.json
python3 -B skills/noraflow/workflow.py < docs/evals/p4/router.json
python3 -B -m unittest docs.evals.learning_replay
```

完整输入、盲包、审计和输出协议见[持续改进协议](../skills/noraflow/references/learning.md)。这组回放由 tests.test_intake 载入，PR 的技能与评测改动及主干全量检查会运行。CI 不自动发起在线实验。

### 比较两份工作流源码

准备两个已人工审过的本地版本。CONTROL 指向基线的 skills/noraflow 目录。示例使用只对本轮有效的临时目录。正式试验应妥善保留登记和结果。

```bash
out=$(mktemp -d)
tool=skills/noraflow/run_routes.py
python3 -B "$tool" freeze --control "$CONTROL" --variant skills/noraflow \
  < docs/evals/p4-router.json > "$out/plan.json"
python3 -B "$tool" run --control "$CONTROL" --variant skills/noraflow \
  < "$out/plan.json" > "$out/result.json"
```

冻结后会检查两个目录下 Python 文件的内容摘要。每项在新的目录用隔离解释器执行固定的 workflow.py；环境只提供临时 HOME 和系统 PATH。它不能隔离恶意代码、网络或主机文件访问，禁止将未审查的代码当作可信版本。适用于不依赖真实仓库的结构化输入。需要真实仓库行为时另用临时仓库和可观察结果。历史控制组缺新流程会正常拒绝未知任务，负对照应保持原行为。

### 连续改进

在当前会话复盘用户纠正和失败事件。可以使用以下输入检查重复导入。两次记录引用同一份证据，计为一个事件。

```json
{"playbook":"correct","learning":{"events":[
  {"domain":"process","rule":"启动记录","condition":"汇总","gap":"漏传","event":"t1","evidence":"log-1"},
  {"domain":"process","rule":"启动记录","condition":"汇总","gap":"漏传","event":"alias","evidence":"log-1"}
]}}
```

将可重复错误优先转成结构或检查，再以旧错误作失败对照。只有仍需工程判断的文字才做消融。采纳建议时另起获准变更，保留原始样例与可回退版本。切勿在不利结果出现后放宽阈值、删样本或直接重写已安装规则。
