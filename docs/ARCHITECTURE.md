# noraflow 架构与门禁规范（V1）

## 1. 核心铁律

1. **零外部 Skill 耦合**：7 个 `noraflow*` Skill 完全原生自包含，绝不调用或嵌套任何 `superpowers:*` 或第三方 Skill。
2. **单一事实源**：
   - 业务规格真相在 `openspec/specs/` 与 `openspec/changes/<id>/`（由 `openspec` CLI 管理）；
   - 架构不变量真相在 `.invar/` 与 `~/.invar/`（由 `invar` MCP/CLI 强制校验）；
   - 变更过程锚点在 `openspec/changes/<id>/meta.yaml`（个人开发轻量工单，预留外部 `ticket_url`）。
3. **默认单 Agent 优先**：遵循单 Agent 顺序执行，禁止未经用户确认私自派生自定义/并发子代理；上下文防污染靠**阶段间文档接力**（Spec 定稿后可开新会话直接读磁盘文件进入 Build）。
4. **证据优先（Verification Before Completion）**：未亲眼看到本轮新鲜命令输出、截图或 `invar verify` 的 `evidenceDigest`，严禁宣称“已完成/已通过”。
5. **受保护分支禁直推**：所有改动在独立分支或 Worktree 完成，经 PR 合入，绝不直推 `main`/`develop`。

---

## 2. 端到端阶段与 Skill 契约

| 阶段 | 负责 Skill | 输入 | 输出产物 | 硬门禁 |
| :--- | :--- | :--- | :--- | :--- |
| **-1. 上游 PRD 池** | `noraflow-prd` | 新需求想法或飞书多维表格需求池 | 飞书 PRD 云文档 + 多维表格记录 / `负责人`+`Doing` 并发接单锁 | 接单前必复检未占用；复杂需求建独立 PRD 文档，小需求不滥建文档 |
| **0. 路由与定级** | `noraflow` | 用户需求/报错/PR | 模式（0/A/B/C）、风险等级（L1/L2/L3）、是否启用 Invar | 绝不直接写业务代码 |
| **1. 意图对齐** | `noraflow-start` | 模式 A (L2/L3) 或升级的 Bug | `openspec/changes/<id>/proposal.md` + `meta.yaml` | L3 必须获人工确认范围后才进阶段 2 |
| **2. 规格与计划** | `noraflow-spec` | 已定稿的 `proposal.md` + `openspec/specs/` + (可选) `invar_arch_map` | Delta `specs/` + `design.md` + `tasks.md` + `openspec validate --strict` 通过 | **开工硬门禁**：L2 合并审批一次；L3 分步审设计与回滚计划；未获批准禁写代码 |
| **3. 隔离实施** | `noraflow-build` | 获批的 `tasks.md`（或 L1 明确需求） | 分支/Worktree + 代码 + 配套测试 + 勾选完毕的 `tasks.md` | 含 `.invar/` 时遵循 T1/T2 且禁 `//nolint`；触发升级条件立刻停手 |
| **旁路：根因调试** | `noraflow-debug` | 故障/报错/测试失败 | 根因结论 + 稳定复现的失败回归测试 + 修复建议（L1 或升级 L2） | **无根因禁改代码**；3 次失败强制停机重审架构 |
| **4. 验证与审查** | `noraflow-verify` | 待验收分支/Worktree | 三道防线真实输出 + 三段审查报告 + **PR 证据包** | 存在 🔴 Critical 或 `invar verify` 非 PASS 禁止进入交付 |
| **5. 交付与归档** | `noraflow-ship` | 通过验证的分支与 PR 证据包 | 远程开发分支 + PR（合并后：`openspec archive` + 清理 Worktree + 双路沉淀） | 禁直推主干；PR 未合并前绝不提前归档 |

---

## 3. L1 / L2 / L3 自动升级护栏

即使初始定级为 **L1 Fast**，在实施过程中出现以下任一情况，Agent **必须暂停编码**并提议升级为 **L2 或 L3**：

1. 实际改动扩散到 **3 个以上模块/包**；
2. 触及 **数据库 Schema、权限/认证逻辑、公开 API 契约或安全边界**；
3. 仓库存在 `.invar/` 且需要修改 `.invar/` 契约文件或新增第三方直接依赖（直接建议升 **L3**）；
4. 同一个问题连续 **2 次**修复尝试均未彻底解决。

---

## 4. Invar 自动探测与双端回退协议

所有 `noraflow*` Skill 按统一规则集成 Invar：

1. **激活探测**：检查仓库根目录是否存在 `.invar/`（或 `.invar/architecture.yaml`）。
   - **存在**：设置 `meta.yaml` 中 `invar_enabled: true`，按风险档位执行 T0–T3。
   - **不存在**：设置 `invar_enabled: false`，静默跳过 Invar 步骤；绝不因缺少 `.invar/` 报错。
2. **调用优先级（跨 Antigravity / Claude Code）**：
   - 优先调用当前会话已挂载的 `invar_*` MCP 工具；
   - 若当前客户端未挂载 Invar MCP，自动回退调用本机 `invar` CLI（等价命令见下表）。

| 治理阶段 | 优先 MCP 工具 | 等价 CLI 回退 | 嵌入 Skill |
| :--- | :--- | :--- | :--- |
| 影响域定位 | `invar_feature_map` | `invar feature list` / `invar feature affected` | `noraflow-start` |
| **T0 立轨** | `invar_arch_map` / `invar_convention` / `invar_pattern_explain` | `invar arch map <dir>` / `invar convention <card> --playbook <id>` / `invar pack explain <pack>` | `noraflow-spec` |
| **T1 写前预拦 & 生成** | `invar_new` / `invar_blueprint_apply` | `invar new` / `invar blueprint apply` / `invar guard --pre-write <path>` | `noraflow-build` |
| **T2 写中秒查** | `invar_check(profile="edit")` | `invar check --profile edit --file <path>` | `noraflow-build` |
| 规则诊断解释 | `invar_rules_explain` | `invar rules explain <ruleId>` | `noraflow-debug` |
| **T3 行为合龙 & 契约 Diff** | `invar_verify(profile="task")` / `invar_arch_diff` | `invar verify --profile task --base <ref>` / `invar arch diff <ref>` | `noraflow-verify` |
| **CI 策略锁 & 跨项目沉淀** | — | `invar verify --profile ci --trusted-policy-ref origin/main` / `invar convention init --global` | `noraflow-ship` |

---

## 5. V2 预留扩展接口

1. **外部工单中枢（GitHub Issues / 飞书任务 / Multica）**：
   - 通过 `meta.yaml` 的 `ticket.system` / `ticket.id` / `ticket.url` 挂载，不改变 OpenSpec 目录与 Skill 主流程。
2. **Deploy 双审批（合并审批 + 上线审批）**：
   - 合并后可接入环境部署 CLI，并按 `templates/v2-hooks/release-record.md.tmpl` 留存版本、时间、状态与回滚步骤。
3. **Maintain 线上闭环**：
   - 线上告警按 `templates/v2-hooks/incident-record.md.tmpl` 生成事件单：故障授权走 `noraflow-debug` 修复 + 补回归测试；体验/产品问题回流 `noraflow-start` 开启下一轮 `proposal.md`。
