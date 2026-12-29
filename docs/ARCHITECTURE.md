# noraflow 架构与门禁规范（V1）

## 0. 所有入口共同的前置判断

[验收入口](../skills/noraflow/references/acceptance.md) 先于下表所有创建、自动路由及恢复动作。只读咨询直接答复。逐项核实的机械编辑简化对齐，其他任务确认前只读，默认单问。确认后以同版验收编号执行 [T0.5](../skills/noraflow/references/research.md)，再按范围写计划。L2/L3 另走各自审批。记录、交付及防复发遵循 [EV 与 EP](../skills/noraflow/references/evidence.md) 和 [分层验证](CI.md)。首版没有灰度或自动部署。

## 1. 核心铁律

1. **零外部 Skill 耦合**：8 个 `noraflow*` Skill 完全原生自包含，绝不调用或嵌套任何 `superpowers:*` 或第三方 Skill。
2. **单一事实源**：
   - 业务规格真相在 `openspec/specs/` 与 `openspec/changes/<id>/`（由 `openspec` CLI 管理）；
   - 架构不变量真相在 `.invar/` 与 `~/.invar/`（由 `invar` MCP/CLI 强制校验）；
   - 变更过程锚点在 `openspec/changes/<id>/meta.yaml`（L2/L3 轻量工单）；从飞书需求池认领的任务（含跳过 OpenSpec 的 L1 Fast 与 L2/L3）统一在 PR Description（及可选 Commit Trailer）写入机器可解析锚点 `Feishu-PRD: <project>:<table_id>:<record_id>`。
3. **默认单 Agent 优先**：遵循单 Agent 顺序执行，禁止未经用户确认私自派生自定义/并发子代理；上下文防污染靠**阶段间文档接力**（Spec 定稿后可开新会话直接读磁盘文件进入 Build）。
4. **证据优先（Verification Before Completion）**：未亲眼看到本轮新鲜命令输出、截图或 `invar verify` 的 `evidenceDigest`，严禁宣称“已完成/已通过”。
5. **保护原工作区**。确认后先建对应分支或工作树，再写 OpenSpec。已有草稿只复制当前变更，逐项比对并保留原文件。禁止为清空状态删除已有工作。
6. **多 Session `go test` 与重型 Go 工具资源门禁（防 `-race`/SSA 爆内存与换页抖动）**：Go 项目开发期（`noraflow-build` / `noraflow-debug`）默认定向单测且不加 `-race`，`-race` 与全量测试归入主分支或仓库显式要求的专项核验；所有 `go test` 统一经由 `~/.local/bin/go-test-guarded`、仓库 `make test` / `scripts/test.sh` 或内置同源锁的 `invar verify` 执行，重型分析工具（`govulncheck ./...`、`golangci-lint`、全仓 `go build`）经 `~/.local/bin/go-tool-guarded` 执行。三者共享 `/tmp/noraflow-go-test-<uid>.lock` 跨 Session `flock` 锁、内存/PSI/负载准入门禁、运行期有界 `-p`/`-parallel` + `GOMAXPROCS`/`GOGC`/`GOMEMLIMIT` 限流，并在支持 cgroup v2 委托的 Linux 主机上通过 `systemd-run --user --scope` 施加整棵进程树的 `MemoryHigh`/`MemoryMax`/`MemorySwapMax` 硬顶。Claude Code 与 Codex 侧可经 `./scripts/install-links.sh --with-hooks` 注册 `PreToolUse` 钩子自动拦截裸 `go test -race` 与全仓 `govulncheck`。

---

## 2. 端到端阶段与 Skill 契约

| 阶段 | 负责 Skill | 输入 | 输出产物 | 硬门禁 |
| :--- | :--- | :--- | :--- | :--- |
| **-1. 上游 PRD 池** | `noraflow-prd` | 新需求想法或飞书多维表格需求池 | 飞书 PRD 云文档 + 多维表格记录 / `负责人`+`Doing` 并发接单锁 + `Feishu-PRD: <project>:<table_id>:<record_id>` 锚点 | 接单前必复检未占用；复杂需求建独立 PRD 文档，小需求不滥建文档 |
| **0. 路由与定级** | `noraflow` | 用户需求/报错/PR | 模式（0/A/B/C）、风险等级（L1/L2/L3）、是否启用 Invar | 绝不直接写业务代码 |
| **1. 意图对齐** | `noraflow-start` | 模式 A (L2/L3) 或升级的 Bug | `openspec/changes/<id>/proposal.md` + `meta.yaml`（推荐先建 Worktree 再落盘） | L3 必须获人工确认范围后才进阶段 2 |
| **2. 规格与计划** | `noraflow-spec` | 已定稿的 `proposal.md` + `openspec/specs/` + (可选) `invar_arch_map` | Delta `specs/` + `design.md` + `tasks.md` + `openspec validate --strict` 通过；批准后同步飞书 `已定稿` | **开工硬门禁**：L2 合并审批一次；L3 分步审设计与回滚计划；未获批准禁写代码 |
| **3. 隔离实施** | `noraflow-build` | 获批的 `tasks.md`（或 L1 明确需求） | 分支/Worktree（含残留 `openspec/` 迁移）+ 飞书中间态同步 + 代码/测试 + 勾选完毕的 `tasks.md` | 含 `.invar/` 时遵循 T1/T2 且禁 `//nolint`；触发升级条件立刻停手 |
| **旁路：根因调试** | `noraflow-debug` | 故障/报错/测试失败 | 根因结论 + 稳定复现的失败回归测试 + 修复建议（L1 或升级 L2） | **无根因禁改代码**；3 次失败强制停机重审架构 |
| **4. 验证与审查** | `noraflow-verify` | 待验收分支/Worktree | 三道防线真实输出 + 三段审查报告 + **PR 证据包**（含 `Feishu-PRD:` 行） | 存在 🔴 Critical 或 `invar verify` 非 PASS 禁止进入交付 |
| **5. 交付与归档** | `noraflow-ship` | 通过验证的分支与 PR 证据包 | 远程开发分支 + PR + `openspec archive` + 清理 Worktree + 飞书 `PR Review`/`Done` 闭环（检查 `meta.yaml` 与 `Feishu-PRD:`）+ 双路沉淀 | 禁直推主干；PR 未获人工批准（Gate 3）前绝不提前归档 |

### 归档策略（Gate 3 审批后）
- **单人 / 快速通道默认（Single PR）：** PR 通过审查并获人工批准（Gate 3）后，在合并前于已验证的特性 PR 上追加最后一个 `openspec archive <change-id> --yes` 提交，一次干净合入代码 + 同步后的 `openspec/specs/` + `openspec/changes/archive/`，合并后再清理 Worktree 并同步飞书 `Done`。
- **多人评审 / 严格 Diff 模式（Two PRs）：** 先合入特性 PR，再从最新 `origin/main` 切出微小收尾分支 `chore/archive-<change-id>` 提交归档 PR 合入，绝不直推 `main`。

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
   - **不存在**：设置 `invar_enabled: false`，跳过 Invar 步骤。评审时记「不适用（未启用）」，项目自身验证照常执行。
2. **调用优先级（跨 Antigravity / Claude Code）**：
   - 优先调用当前会话已挂载的 `invar_*` MCP 工具；
   - 若当前客户端未挂载 Invar MCP，自动回退调用本机 `invar` CLI（等价命令见下表）。
   - 已启用但两者均不可用，保留启用标记，记「未运行」，列明受阻原因、负责人、目录和补测命令。执行返回非 PASS 则记「失败」，保留原报告。两者均阻止验证通过和交付。
3. **多工作区 / Worktree 的 `workdir` 绑定铁律**：
   - 在多工作区会话或 Git Worktree 中调用全局 `invar_*` MCP 工具（如 `invar_arch_map`、`invar_feature_map`、`invar_check`、`invar_verify`、`invar_arch_diff`、`invar_new`、`invar_blueprint_apply`、`invar_rules_explain`）时，**必须显式传入 `workdir="<target-repo-or-worktree-abs-path>"`**，避免误扫 MCP 进程默认目录。
   - 回退 CLI 时，同样显式传入 `-C "<target-repo-or-worktree-abs-path>"` 或先切换到目标目录再执行。

| 治理阶段 | 优先 MCP 工具（均传 `workdir`） | 等价 CLI 回退（带 `-C <path>`） | 嵌入 Skill |
| :--- | :--- | :--- | :--- |
| 影响域定位 | `invar_feature_map(workdir=...)` | `invar -C <path> feature list` / `affected` | `noraflow-start` |
| **T0 立轨** | `invar_arch_map` / `invar_convention` / `invar_pattern_explain` | `invar -C <path> arch map <dir>` / `convention` / `pack explain` | `noraflow-spec` |
| **T1 写前预拦 & 生成** | `invar_new` / `invar_blueprint_apply` | `invar -C <path> new` / `blueprint apply` / `guard --pre-write <path>` | `noraflow-build` |
| **T2 写中秒查** | `invar_check(workdir=..., profile="edit")` | `invar -C <path> check --profile edit --file <path>` | `noraflow-build` |
| 规则诊断解释 | `invar_rules_explain(workdir=..., ruleId=...)` | `invar -C <path> rules explain <ruleId>` | `noraflow-debug` |
| **T3 行为合龙 & 契约 Diff** | `invar_verify(workdir=..., profile="task")` / `invar_arch_diff` | `invar -C <path> verify --profile task --base <ref>` / `arch diff <ref>` | `noraflow-verify` |
| **CI 策略锁 & 跨项目沉淀** | — | `invar -C <path> verify --profile ci --trusted-policy-ref origin/main` / `invar convention init --global` | `noraflow-ship` |

跨仓变更在 verify 按[评审指南](CROSS_REPO_REVIEW.md)核对消费者实际版本和报告，ship 前复核是否仍适用。复核别仓的结果时标明执行方。

---

## 5. V2 预留扩展接口

1. **外部工单中枢（GitHub Issues / 飞书任务 / Multica）**：
   - 通过 `meta.yaml` 的 `ticket.system` / `ticket.id` / `ticket.url` 挂载，不改变 OpenSpec 目录与 Skill 主流程。
2. **Deploy 双审批（合并审批 + 上线审批）**：
   - 合并后可接入环境部署 CLI，并按 `templates/v2-hooks/release-record.md.tmpl` 留存版本、时间、状态与回滚步骤。
3. **Maintain 线上闭环**：
   - 线上告警按 `templates/v2-hooks/incident-record.md.tmpl` 生成事件单：故障授权走 `noraflow-debug` 修复 + 补回归测试；体验/产品问题回流 `noraflow-start` 开启下一轮 `proposal.md`。
