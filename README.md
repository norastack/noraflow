# noraflow

> 个人 AI Native 研发工作流：**OpenSpec（业务规格真相）× Invar（架构不变量与确定性门禁）× 自研原生 Skills（人机协作流程）**

本仓库是 `noraflow` 工作流的**单一事实源（Single Source of Truth）**，原生兼容 **Codex**、**Claude Code** 与 **Antigravity**，零第三方 `superpowers` 技能耦合。

---

## 从一个入口开始

在 Codex 中选择 `$noraflow`，在 Claude Code 中使用 `/noraflow`。两个入口读取相同流程。默认 B 在验收时一起确认普通技术决策范围。用 `--hybrid` 让主会话实施、一个独立 Agent 只读复核。显式 `--auto` 仅为当前任务选择 C，由主会话评估委派收益。中途可说“切回 B”或“只给方案”。

```text
/noraflow 解释网关的限流链路，只读
/noraflow 增加请求指标，普通技术方案你决定，做到本地验收
/noraflow --hybrid 排查接口超时并修复，由独立 Agent 复核，不推送
/noraflow --auto 迁移多个独立模块，完成本地验证
/noraflow 继续昨天的请求指标变更
```

入口按目标选择主流程，直接调用原阶段技能仍受同一限制。详见[任务与恢复](docs/WORKFLOW.md)。

显式授权多 Agent 后可选 Arena 比较设计、Swarm 分片工作或 Interrogate 复核问题。参见[使用示例和限制](docs/WORKFLOW.md#工程判断和多-agent)及[双端验证](docs/evals/engineering-results.md)。

[评测和持续改进](docs/WORKFLOW.md#评测与持续改进)也从同一入口使用。说“比较新旧技能”“复盘本次工作”“检查反复出现的问题”或“精简 Agent 指令”即可。可[本地复算对照和消融结果](docs/METRICS_AND_EVALS.md#5-在本地复算-p4)，无需在线模型。

[本机研发指标](docs/METRICS_AND_EVALS.md#自动采集日常研发指标)启用后，日常按原方式使用即可。用 `$noraflow 看最近两周的交互和返工` 或 `/noraflow 看哪些任务最消耗上下文` 查询。主会话、子 Agent 与任务合计分别统计。按项目和 change_id 可查看各工作者明细，缺失或尚未结束的用量标记覆盖状态。参见[子任务实测](docs/evals/agent-usage-results.md)。详见[双端实测](docs/evals/metrics-results.md)。

## 调研一个项目后，哪些值得复用？

单独调研仓库时，NoraFlow 会在对话中给出**可复用成果清单**。研发中的技术调研和验收复盘也使用同一套[分流规则与示例](skills/noraflow/references/routing.md)。

例如研究一次 SQL 连接失败，同时可以发现三件事。通用的失败清理代码可提给 [gobase](https://github.com/norastack/gobase)，特定版本的接线模板随库放在 `gobase/invar/`，通用的逆序释放原则由 [Invar](https://github.com/norastack/invar) 维护。租户路由留在业务仓。每项只建议一个维护位置，调研不会自动改动目标仓库。

## Go 项目接入与日常研发

[研发阶段与 Code Map 流程图](docs/ARCHITECTURE.md) · [CI 与交付检查](docs/CI.md) · [PR 证据模板](templates/pr-evidence.md.tmpl)

### 新项目自动接管

在 8 个流程技能之外，`integrations/invar-init` 负责初始化时的会话交接。它由同一份 NoraFlow 源分发到 Codex 的 `~/.agents/skills` 与 Claude Code 的 `~/.claude/skills`。安装器为现有全局指令追加标记块，保留用户内容。只更新这项集成时在实际使用的 NoraFlow 检出中运行以下命令。

```bash
./scripts/install-links.sh --invar-init-only --with-hooks --dry-run
./scripts/install-links.sh --invar-init-only --with-hooks
./scripts/install-links.sh --invar-init-only --with-hooks --status
```

`--with-hooks` 追加 PostToolUse 通知。只在初始化命令报告未完成语义时向当前会话返回固定提示，不启动模型、不改信任设置。Codex 对新 Hook 有单独的信任审核。未获信任时仍保留全局指令和技能。安装后使用新会话加载指令。用户直接在普通终端执行命令时没有模型会话，待办留待后续接入。无目标项目会报告零项。只移除这项集成可用 `./scripts/install-links.sh --invar-init-only --uninstall`。修改前的配置备份仅存本机。

### 已有项目与日常变更

Go 项目用 `scripts/init-project.sh <目录> --with-invar` 首次接入。开发期间只读取 Git 里的 Code Map，用 `invar codemap graph --format entries` 发现入口，从自动生成的节点图双向追踪调用、引用和接口实现，并核对当前差异。测试全部通过后由 Verify 运行一次 `invar codemap update`，再用 `invar codemap check` 和 `invar codemap semantics check` 核对漂移与覆盖。当前 Codex 或 Claude Code 会话在接入时自动分析全部入口，收尾仅处理变化影响到的入口。收尾脚本退出 3 且提示 Agent continuation required 时继续处理待办。Ship 和 CI 只读。见 [Code Map 与复用检查](skills/noraflow/references/code-map.md)。

## 用户提出改动后

用户说“跳跃顺一点”时，先问影响最大的一点，例如“是按下却没跳起来，还是空中轨迹或动画不自然？” 如果是按键时机，再解释晚按容错与早按缓冲。用户能先了解概念、体验参数，再决定要哪些行为。试过某个数值不会自动把它写进需求。

1. 从[共用入口](skills/noraflow/references/acceptance.md)核对历史与授权，默认每轮只问一个关键问题。支持[术语追问和隔离演示](skills/noraflow/references/dialogue.md)。判定器和跳跃 D1 生成器仅需 Python 3，交互在浏览器中离线运行。
2. 确认本版可观察行为和验收编号，再保存或引用[PRD](templates/prd.md.tmpl)。可使用对话、获准的本地记录或已有规格。只写 PRD 到此结束，无需飞书。
3. [生产级技术调研](skills/noraflow/references/research.md)先查本地和 Invar，缺口再查上游。承诺变化需重新确认新版，随后再做设计和计划。只要计划到此结束。
4. 按风险取得技术审批和实施许可，隔离开发并验证。[证据与复盘](skills/noraflow/references/evidence.md)核对实际候选修订，提出可复用实践和防复发措施。推送、发布、写入外部知识库分别核实权限。

只读答疑与评审交付结论即停。唯一、精确、不改变行为的低风险机械编辑可简化。八个 Skill 的直接调用、历史恢复和评审转修复遵循同一流程。

- [分层 CI](docs/CI.md) 和 [隔离回放](docs/evals/acceptance.md) 包含启用顺序、回退、验证命令和限制。
- **Go 项目**从[开发与评审指南](skills/noraflow/references/go-development.md)选择本次变更涉及的检查项。指南用 Nora 的就绪探针演示如何把用户场景写成接口约定、故障测试和 [PR 证据](templates/pr-evidence.md.tmpl)。

## 三层正交架构

| 层级 | 负责工具 | 职责边界 | 知识沉淀位置 |
| :--- | :--- | :--- | :--- |
| **业务规格层** | `openspec` CLI (`>=2.2.0`) | 定义 **做什么 & 为什么**：意图、交互/异常、Given/When/Then 验收、变更历史 | `openspec/specs/` + `openspec/changes/archive/` |
| **架构门禁层** | `invar`（MCP 优先 / CLI 兜底） | 定义 **架构边界怎么守 & 骨架怎么同源生成**：T0–T3 分层拓扑、PatternPack 脚手架、封死 `//nolint`、密码学 `evidenceDigest`（检测到 `.invar/` 自动激活，无则优雅跳过） | `.invar/`（单仓契约）+ `~/.invar/`（跨项目架构记忆） |
| **流程编排层** | `skills/noraflow*`（8 个原生 Skills） | 定义 **人机怎么协作交接**：版本化 PRD 与可选飞书建档、认领锁（`noraflow-prd`）、模式路由、L1/L2/L3 风险门禁、苏格拉底澄清、微任务拆解、Worktree/TDD、根因调试、PR 证据包、分支交付 | 本仓库 `skills/`（软链分发至双端） |

---

## 新机快速搭建（Fresh Machine Bootstrap）

在一台全新机器上从零配齐 `noraflow`（Antigravity + Claude Code 双端）：

```bash
# 1. 安装基础 CLI：openspec、gh、可选 lark-cli（飞书 PRD 池）
npm install -g @fission-ai/openspec@latest
# 安装 GitHub CLI（gh）并登录：https://cli.github.com/
gh auth login
# （可选）安装 lark-cli 并登录用户态（供 noraflow-prd 读写飞书多维表格与云文档）
lark-cli auth login

# 2. 克隆并安装 Invar（默认编译并安装到 ~/.local/bin/invar，确保 ~/.local/bin 在 PATH 中）
git clone git@github.com:norastack/invar.git ~/workspace/invar
cd ~/workspace/invar && make install

# 3. 克隆 noraflow，安装 8 个 Skills 软链 + ~/.local/bin 辅助脚本 + 全局规则 + PreToolUse 防抖动 Hook + 本仓 pre-push 钩子
git clone git@github.com:norastack/noraflow.git ~/workspace/noraflow
cd ~/workspace/noraflow
./scripts/install-links.sh --with-rules --with-hooks
# 使用默认钩子目录时保留已有钩子和软链接
if ! git config --get core.hooksPath >/dev/null && test -d .git; then
  mkdir -p .git/hooks
  for hook in pre-commit pre-push; do
    if ! test -e ".git/hooks/$hook" && ! test -L ".git/hooks/$hook"; then
      install -m 0755 "templates/githooks/$hook" ".git/hooks/$hook"
    fi
  done
fi

# 4. 配置双端 Invar MCP（优先 MCP，未挂载时各 Skill 自动回退 invar CLI）
#    - Antigravity: 在 ~/.gemini/config/mcp_config.json 的 mcpServers 中添加：
#        "invar": { "command": "invar", "args": ["mcp"] }
#    - Claude Code: 在 ~/.claude.json 配置全局 mcpServers，或在业务仓用 `invar ide init` 生成 .mcp.json
#    （多工作区 / Worktree 会话调用全局 invar_* MCP 时，统一传 workdir="<目标仓或Worktree绝对路径>"）

# 5. （可选，使用 noraflow-prd 时）准备本机飞书 PRD 注册表（不入 Git，权限 600）
mkdir -p ~/.config/noraflow
cp templates/prd-registry.example.yaml ~/.config/noraflow/prd-registry.yaml
chmod 600 ~/.config/noraflow/prd-registry.yaml
# 按模板填入个人/团队的飞书 Base / Table / Drive 文件夹 Token

# 6. 运行环境体检确认全绿
./scripts/doctor.sh
```

---

## 快速上手

### 1. 检查本机环境与冲突
```bash
./scripts/doctor.sh
```

### 2. 预览并安装双端软链（Antigravity + Claude Code）
```bash
# 先预览将创建的软链，不做任何修改
./scripts/install-links.sh --dry-run

# 确认无误后正式安装（加 --with-rules 同步软链 rules/*.md 到 ~/.gemini/config/rules/；加 --with-hooks 注册 Claude Code / Codex 的 go test -race 拦截 Hook）
./scripts/install-links.sh --with-rules --with-hooks

# 查看当前软链状态 / 卸载
./scripts/install-links.sh --status
./scripts/install-links.sh --uninstall --with-rules --with-hooks
```

> 提示：如果 `~/.claude/skills/` 仍挂有旧版 `superpowers` 技能软链，`doctor.sh` 会列出可能抢占触发词的同名/同类技能，建议确认切换后手动停用旧软链。

### 3. 在目标业务仓库接入 `noraflow`
```bash
# 普通项目（OpenSpec + AGENTS.md 模板 + 保留现有钩子，在默认目录安装缺少的 pre-commit 和 pre-push）
./scripts/init-project.sh /path/to/your-repo

# Go / K8s 等需要架构硬门禁的项目（额外初始化 .invar/、IDE Hooks，并安全挂载 .invar/hooks/pre-commit）
./scripts/init-project.sh /path/to/your-repo --with-invar --preset hexagonal-go
```

---

## 三档风险与人工门禁速查

| 档位 | 适用场景 | 需求确认后的人工门禁 | Git 隔离与 Invar 深度 |
| :--- | :--- | :--- | :--- |
| **L1 Fast** | 文案/样式、明确单点 Bug、局部小改 | **1 次**（PR 合并） | 普通分支；含 `.invar/` 时跑 T2 `check(edit)` + T3 `verify(task)` |
| **L2 Standard** | 常规新功能、多文件改动、接口调整（日常主力） | 普通技术决定随目标明确委托，或另审规格与任务。合并独立授权 | 推荐 Worktree；核心逻辑 TDD；完整 Invar T0→T3 |
| **L3 High-Risk** | 架构/权限/数据迁移/删老兼容/改动 `.invar/` 或加依赖 | **4 次**（① 范围 ② 规格设计 ③ 计划与回滚 ④ 走查+合并） | 强制 Worktree + 基线测试 + 严格 TDD + `invar_arch_diff` + 回退走查及本仓要求的专项验证 |

---

## 仓库目录导航

- [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)：完整状态机、门禁规则、Worktree 时序、升级护栏、Invar 集成与 V2 扩展协议
- [跨仓变更评审](./docs/CROSS_REPO_REVIEW.md) 说明如何引用消费者实测、退回缺失证据、验证回退范围。单仓改动可以省略跨仓段落。
- [docs/METRICS_AND_EVALS.md](./docs/METRICS_AND_EVALS.md)：交付周期 / 交接等待 / 返工率三项指标与 Agent Evals 试跑指南
- `skills/`：8 个原生双端兼容 Skills（`noraflow-prd`、`noraflow`、`noraflow-start`、`noraflow-spec`、`noraflow-build`、`noraflow-debug`、`noraflow-verify`、`noraflow-ship`）
- `rules/`：全局规则（`git-pr-workflow.md`、`go-test-resource-guard.md`，可通过 `./scripts/install-links.sh --with-rules` 安装至 `~/.gemini/config/rules/`）
- `templates/`：接入业务仓库与本机配置的标准模板（`AGENTS.md.tmpl`、`meta.yaml.tmpl`、`prd.md.tmpl`、`pr-evidence.md.tmpl`、`prd-registry.example.yaml`、`githooks/pre-push`、V2 Deploy/Maintain 模板）
- `scripts/`：`doctor.sh`、`install-links.sh`、`init-project.sh`、`go-test-guarded.sh`（跨 Session `go test` 资源门禁 + 运行期 cgroup/内存硬顶，软链至 `~/.local/bin/go-test-guarded`）、`go-tool-guarded.sh`（`govulncheck`/`golangci-lint`/`go build` 等重型工具通用门禁，软链至 `~/.local/bin/go-tool-guarded`）、`pretool-guard-go-test.sh`（Claude Code / Codex 裸 `go test -race` 与全仓 `govulncheck` 拦截 Hook）
- `.github/workflows/ci.yml`：增量 PR、独立主分支全量验证及证据归档

> **本机隐私配置**：`noraflow-prd` 仅在对接飞书时从 `~/.config/noraflow/prd-registry.yaml`（权限 `0600`，不入 Git）读取个人/团队飞书 Base 与云盘文件夹 Token；首次配置可参考 [`templates/prd-registry.example.yaml`](./templates/prd-registry.example.yaml)。
