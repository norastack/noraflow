---
name: noraflow-prd
description: >-
  Upstream PRD intake, backlog management, and multi-session claim/sync workflow backed by
  Feishu Base (研发需求与 PRD 池) and Feishu Drive PRD folders, configured via local
  ~/.config/noraflow/prd-registry.yaml. Use when the user asks to draft/create/log a PRD into
  the PRD pool, list or claim an unclaimed PRD to develop (Doing/Done concurrency lock), or
  sync PRD execution status back to Feishu Base.
  Triggers: noraflow-prd, 落 PRD, 写 PRD, 新建 PRD, 进需求池, 需求池, 认领 PRD, 认领需求,
  看需求池, 同步 PRD 进度.
---

# noraflow-prd — Feishu PRD Pool Intake, Claim Lock & Lifecycle Sync

**Entry gate, including direct calls and resume.** Read [acceptance.md](../noraflow/references/acceptance.md) first. Run `python3 -B gate.py route` from the noraflow router directory using verified facts on stdin. Honor its stop point before every write, including tickets, tests, planning and initialization. Recheck on scope change or review turning into repair. A read-only request ends with findings. Plan-only ends with the plan. External changes require authorization.

Manage the upstream PRD backlog in Feishu Base and connect it seamlessly to `noraflow` (`OpenSpec + Invar`), providing a structured dual-axis board (`PRD 状态` + `执行进度`) and multi-session claim locks (`负责人` + `Doing`).

## Iron Rules

1. **Always Load Local Registry First:** Read `~/.config/noraflow/prd-registry.yaml` (never commit personal Feishu Base URLs or tokens into Git repos). If missing, guide the user to copy `templates/prd-registry.example.yaml` to `~/.config/noraflow/prd-registry.yaml` (`chmod 600`) or offer to bootstrap a new Feishu Base + Drive folder via `lark-base` / `lark-drive`.
2. **Always use `--as user`** for Feishu Base (`lark-cli base`) and Feishu Docs/Drive (`lark-cli docs` / `lark-cli drive`). Never guess CLI flags; consult `lark-base` / `lark-doc` / `lark-drive` references when needed.
3. **Tiered Document Discipline (Avoid Doc Sprawl):**
   - **L1 Fast / small localized tasks:** Record directly in the Base row (`背景与目标` + `不做清单`) — do NOT create a separate Feishu Doc unless the user explicitly asks.
   - **L2 Standard / L3 High-Risk / complex PRDs:** Create a standalone Feishu Doc in the project's Drive PRD folder, then link it in the Base row's `PRD 详情文档` column.
4. **Claim-Before-Code Concurrency Lock:** Before coding or creating a worktree for a backlog item, re-read the record (`+record-get`) to confirm `执行进度 == Todo` and `负责人` is empty, then, only for confirmed work with claim permission, write `执行进度 = ["Doing"]` and `负责人 = "<agent-or-owner-name>"` so concurrent sessions automatically skip it.
5. **Never Write Production Code in This Skill:** After drafting or claiming a PRD, hand off to `noraflow` / `noraflow-start` (L2/L3) or `noraflow-build` (L1).
6. **Protect other sessions.** Re-read the owner before updating or releasing a claim. Never clear another session's claim. For any external update without authorization, report the pending handoff locally.

---

## Feishu PRD Pool Registry (`~/.config/noraflow/prd-registry.yaml`)

Read `feishu.{base_token, base_url}` and `projects.<project>.{table_id, kanban_view_id, prd_folder_token, prd_folder_url}` from `~/.config/noraflow/prd-registry.yaml` before issuing any `lark-cli` call.

*(If the user asks to onboard a new project, create a matching `<project> 需求池` table in the configured Base with the identical schema + `<Project> PRD 文档` Drive folder, and append it to `~/.config/noraflow/prd-registry.yaml`.)*

### Dual-Axis Schema Fields
- **`PRD 状态`**: `草稿` | `待评审` | `已定稿` | `已废弃`
- **`执行进度`**: `Todo` | `Doing` | `PR Review` | `Done` | `Blocked`
- **`负责人`** (`text`): Empty (`null`) when unclaimed; when an Agent or human claims the PRD, it writes its own name/identifier (e.g., `nora-dev`, `agy-dev`, `Antigravity`, `Claude Code`, `Codex`, or owner name)
- **`优先级`**: `P0` | `P1` | `P2` | `P3`
- **`风险档位`**: `L1 Fast` | `L2 Standard` | `L3 High-Risk`
- **Core text / URL fields**: `需求标题`, `背景与目标`, `不做清单 (Non-Goals)`, `PRD 详情文档` (URL), `OpenSpec Change ID`, `PR / Issue 链接` (URL), `里程碑`, `进度备注`, `决策变更 / 放弃原因`

---

## Mode 1 · Draft & Log a New PRD（「落 PRD」/「记需求」）

1. **Load Registry & Clarify (one decision per turn by default):**
   - Load `~/.config/noraflow/prd-registry.yaml` and identify target project (`<project>`).
   - If the user's brief is rough, ask only high-leverage questions that affect scope, boundaries, Non-Goals, priority (`P0`–`P3`), risk tier (`L1/L2/L3`), or dependencies. Skip questions already answered by the prompt or codebase.
   - Briefly inspect the target repo's current architecture/codebase if needed so the PRD grounds in real module paths rather than fiction.
2. **Create Standalone Feishu PRD Doc (L2 / L3 or explicitly requested):**
   - Draft concise Markdown locally (escape bare `<tag>` outside backticks/code blocks per `lark-doc-md.md`, include top callout linking back to `<base_url>`):
     ```markdown
     > **所属项目**：`<project>` ｜ **优先级**：`<P0-P3>` ｜ **风险档位**：`<L1/L2/L3>` ｜ **里程碑**：<milestone>
     > **需求池看板**：[<base_name>](<base_url>)

     ---

     ## 背景与痛点
     ...
     ## 核心范围与方案设计
     ...
     ## 影响模块与依赖（Impact & Dependencies）
     - 涉及包/服务/API/CRD：...
     - 前置依赖 / 关联需求：...
     - 是否涉及 `.invar/` 架构契约或新增第三方依赖：是 / 否
     ## 边界条件与异常流
     ...
     ## 不做清单（Non-Goals）
     ...
     ## 验收标准
     ...
     ```
   - Create inside the project's Drive PRD folder:
     ```bash
     lark-cli docs +create \
       --parent-token "<prd_folder_token>" \
       --title "<PRD title>" \
       --doc-format markdown \
       --content "@./<relative-md-file>" \
       --as user
     ```
   - Verify `ok == true` and check `warnings` is empty; capture `document.url`.
3. **Insert Record into Feishu Base:**
   - Call `lark-cli base +record-batch-create --base-token "<base_token>" --table-id "<table_id>" --as user` populating:
     - `需求标题`, `PRD 状态` (`["待评审"]` if complete draft, `["草稿"]` if exploratory), `执行进度` (`["Todo"]`), `优先级`, `风险档位`, `背景与目标`, `不做清单 (Non-Goals)`, `里程碑`, and `PRD 详情文档` (`"[PRD · <short>](<doc_url>)"` when created). Leave `负责人` empty until an Agent or person claims it (unless explicitly assigned).
4. **Report Back:** Return the clickable Feishu Base link, created `record_id`, and (if created) the Feishu PRD Doc URL. Ask whether to leave it in backlog or immediately claim and start `noraflow`.

---

## Mode 2 · Browse & Claim an Unclaimed PRD to Develop（「从需求池接任务」/「做 #XX」）

1. **Fetch Backlog:**
   ```bash
   lark-cli base +record-list \
     --base-token "<base_token>" \
     --table-id "<table_id>" \
     --field-id "需求标题" --field-id "PRD 状态" --field-id "执行进度" \
     --field-id "负责人" --field-id "优先级" --field-id "风险档位" \
     --field-id "里程碑" --field-id "PRD 详情文档" \
     --format ndjson --output ./prd-pool.ndjson --as user
   ```
2. **Filter Eligible Items:**
   - Exclude `PRD 状态 == 已废弃`.
   - Exclude `执行进度` in `Doing`, `PR Review`, `Done`, `Blocked`.
   - Exclude items where `负责人` is already non-empty (unless the user explicitly asks to take over a specific item or it is assigned to this Agent).
   - Prioritize by `优先级` (`P0 → P1 → P2 → P3`) and respect dependency notes in `里程碑` / `背景与目标`.
3. **Acceptance before claim.** Read the full linked PRD and existing record first. Align via the shared gate. Stop on missing confirmation, plan-only scope or lack of authorization to change the ticket. Only then re-verify availability and acquire the lock.
   - Call `lark-cli base +record-get --base-token "<base_token>" --table-id "<table_id>" --record-id "<record_id>" --as user` to ensure no concurrent session just claimed it.
   - Immediately write the lock with the claiming Agent's name/identity:
     ```bash
     lark-cli base +record-batch-update \
       --base-token "<base_token>" \
       --table-id "<table_id>" \
       --json '{"update_records":{"<record_id>":{"执行进度":["Doing"],"负责人":"<AgentName>","进度备注":"已接单，进入 noraflow 规格/开发"}}}' \
       --as user
     ```
     *(Write the concrete Agent/assignee name, e.g. `"nora-dev"`, `"agy-dev"`, `"Antigravity"`, `"Claude Code"`, `"Codex"`.)*
   - Re-read after writing and compare both owner and state. A read followed by a write cannot guarantee mutual exclusion. Use a conditional update when supported. If ownership or the requirement has changed, stop before creating a branch or writing code.
4. **Load Full PRD Context & Hand Off to `noraflow`:**
   - If `PRD 详情文档` contains a Feishu Doc URL, fetch its full content with `lark-cli docs +fetch --doc "<url>" --as user`.
   - **Canonical Machine-Parseable Linkage Line (Required for BOTH L1 and L2/L3):**
     ```text
     Feishu-PRD: <project>:<table_id>:<record_id>
     ```
     - **PR Description & Commit Trailer:** Whenever a task was claimed via `noraflow-prd` (both **L1 Fast** and **L2/L3**), you MUST write `Feishu-PRD: <project>:<table_id>:<record_id>` verbatim into the PR Description (`templates/pr-evidence.md.tmpl` / PR Evidence Pack), and optionally append it as a Git commit message trailer so `noraflow-ship` can deterministically sync Feishu Base even when L1 skips OpenSpec (`meta.yaml`).
     - **L2 / L3 OpenSpec `meta.yaml`:** Also record the Feishu linkage in `openspec/changes/<change-id>/meta.yaml`:
       ```yaml
       ticket:
         system: "feishu"
         id: "<project>:<table_id>:<record_id>"
         url: "<prd_doc_url_or_base_url>"
       ```
       *(Legacy `<table_id>:<record_id>` in `meta.yaml` remains supported via project lookup in `~/.config/noraflow/prd-registry.yaml`.)*
   - Hand off into **`noraflow-start`** (L2/L3) or **`noraflow-build`** (L1).

---

## Mode 3 · Sync Execution Status Back to Feishu Base (Called by `noraflow-spec` / `noraflow-build` / `noraflow-ship` / Anytime)

Whenever a tracked item — identified via EITHER `openspec/changes/<change-id>/meta.yaml` (`ticket.system == "feishu"`) OR the PR body / commit trailer `Feishu-PRD: <project>:<table_id>:<record_id>` — transitions phase, load `<base_token>` from `~/.config/noraflow/prd-registry.yaml` and update its Base row cleanly via `lark-cli base +record-batch-update --as user`:

| Lifecycle Event | Fields to Update |
| :--- | :--- |
| **Spec approved (`noraflow-spec` Step 5) / Branch created (`noraflow-build` Step 1)** | `PRD 状态: ["已定稿"]`, `OpenSpec Change ID: "<change-id>"` *(omit on L1)*, `进度备注: "分支 <branch> 开发中"` |
| **PR opened (`noraflow-ship` Phase A)** | `执行进度: ["PR Review"]`, `PR / Issue 链接: "[PR #<num>](<pr_url>)"`, `OpenSpec Change ID: "<change-id>"` *(omit on L1)*, `进度备注: "PR #<num> 待审 · <short evidence>"` |
| **PR merged (`noraflow-ship` Phase B)** | `PRD 状态: ["已定稿"]`, `执行进度: ["Done"]`, `进度备注: "已合并 main (<short-sha>) · PR #<num>"` |
| **Blocked** | `执行进度: ["Blocked"]`, `进度备注: "阻塞：<reason>"` |
| **Abandoned (`noraflow-ship` Phase C)** | `PRD 状态: ["已废弃"]`, `执行进度: ["Todo"]`, `负责人: null`, `决策变更 / 放弃原因: "<reason>"` |
