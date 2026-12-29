---
name: noraflow-prd
description: >-
  Draft a versioned PRD in conversation, save it locally with authorization, or cite a matching
  PRD, Issue or spec. Also supports optional Feishu Base intake, backlog inspection, claim
  and lifecycle sync through the configured PRD pool.
  Triggers: noraflow-prd, 落 PRD, 写 PRD, 新建 PRD, 进需求池, 需求池, 认领 PRD, 认领需求,
  看需求池, 同步 PRD 进度.
---

# noraflow-prd — Versioned PRD, Optional Feishu Intake & Claim

**Entry gate, including direct calls and resume.** Read [acceptance.md](../noraflow/references/acceptance.md) first. Run `python3 -B gate.py route` from the noraflow router directory using verified facts on stdin. Recheck before writing, on scope change and before turning review into repair. Stop at read-only advice, an authorized isolated demo, PRD-only or plan-only as requested. For non-mechanical work, confirm acceptance → save or cite the matching PRD → T0.5 → design. Check implementation and external permissions separately.

## Default path · Conversation, existing source or authorized local record

1. Check actual facts and any supplied PRD, Issue or spec against project, change, scope and revision. Use [dialogue and demo guidance](../noraflow/references/dialogue.md) when clarification helps. Keep unconfirmed drafts in conversation.
2. Verify an existing decision or present the complete numbered acceptance draft for confirmation. Once confirmed, save or cite the [versioned PRD](../../templates/prd.md.tmpl) in the authorized location. Use the existing source where possible. A small bug can use a compact record. Preserve history and unresolved decisions separately from commitments.
3. Return the matching `prd.ref` and approval basis. PRD-only ends here. No Feishu registry, credentials, files, tickets, research or planning are required to deliver in conversation. If authorized to continue, run the shared gate again for T0.5, then route within the current scope.
4. Use the following sections only for requested Feishu work. Browsing, creating or updating a record, claiming a task and syncing its status are separate actions. Without permission, keep the proposed update in conversation. A backlog status cannot confer acceptance or implementation approval.

## Feishu Rules

1. **Registry for Feishu operations only.** Never commit personal Feishu Base URLs or tokens into Git repos. If configuration is missing, report the pending external action. For setup, point to `templates/prd-registry.example.yaml` and mode `0600`.
2. **Always use `--as user`** for Feishu Base (`lark-cli base`) and Feishu Docs/Drive (`lark-cli docs` / `lark-cli drive`). Never guess CLI flags; consult `lark-base` / `lark-doc` / `lark-drive` references when needed.
3. **Tiered Document Discipline (Avoid Doc Sprawl):**
   - **L1 Fast / small localized tasks:** Record directly in the Base row (`背景与目标` + `不做清单`) — do NOT create a separate Feishu Doc unless the user explicitly asks.
   - **L2 Standard / L3 High-Risk / complex PRDs:** Create a standalone Feishu Doc in the project's Drive PRD folder, then link it in the Base row's `PRD 详情文档` column.
4. **Claim-Before-Code Concurrency Lock:** Before coding or creating a worktree for a backlog item, re-read the record (`+record-get`) to confirm `执行进度 == Todo` and `负责人` is empty, then, only for confirmed work with claim permission, write `执行进度 = ["Doing"]` and `负责人 = "<agent-or-owner-name>"` so concurrent sessions automatically skip it.
5. **Never Write Production Code in This Skill.** Only hand off authorized work through the shared gate.
6. **Protect other sessions.** Re-read the owner before updating or releasing a claim. Never clear another session's claim. For any external update without authorization, report the pending handoff locally.

---

## Feishu PRD Pool Registry (`~/.config/noraflow/prd-registry.yaml`)

Read `feishu.{base_token, base_url}` and `projects.<project>.{table_id, kanban_view_id, prd_folder_token, prd_folder_url}` from `~/.config/noraflow/prd-registry.yaml` before issuing any `lark-cli` call.

*(Only with explicit authorization for onboarding and local configuration changes, create a matching `<project> 需求池` table in the configured Base with the identical schema + `<Project> PRD 文档` Drive folder, and append it to `~/.config/noraflow/prd-registry.yaml`.)*

### Dual-Axis Schema Fields
- **`PRD 状态`**: `草稿` | `待评审` | `已定稿` | `已废弃`
- **`执行进度`**: `Todo` | `Doing` | `PR Review` | `Done` | `Blocked`
- **`负责人`** (`text`): Empty (`null`) when unclaimed; when an Agent or human claims the PRD, it writes its own name/identifier (e.g., `nora-dev`, `agy-dev`, `Antigravity`, `Claude Code`, `Codex`, or owner name)
- **`优先级`**: `P0` | `P1` | `P2` | `P3`
- **`风险档位`**: `L1 Fast` | `L2 Standard` | `L3 High-Risk`
- **Core text / URL fields**: `需求标题`, `背景与目标`, `不做清单 (Non-Goals)`, `PRD 详情文档` (URL), `OpenSpec Change ID`, `PR / Issue 链接` (URL), `里程碑`, `进度备注`, `决策变更 / 放弃原因`

---

## Mode 1 · Draft & Log a New PRD（「落 PRD」/「记需求」）

1. **Confirm the destination and write scope.** Use the approved PRD above, checking the target project in the registry. Keep the requirement version and confirmation reference even if the Base row uses a different editorial status.
2. **Create Standalone Feishu PRD Doc (L2 / L3 or explicitly requested):**
   - Render the same [PRD template](../../templates/prd.md.tmpl) in Markdown, adding project, priority, risk tier, milestone and board link where known. Escape bare tags outside code. Use a temporary input file only where permitted.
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
     - `需求标题`, `PRD 状态` (`["待评审"]` for pool review or `["已定稿"]` if finalized there), `执行进度` (`["Todo"]`), `优先级`, `风险档位`, `背景与目标`, `不做清单 (Non-Goals)`, `里程碑`, and `PRD 详情文档` (`"[PRD · <short>](<doc_url>)"` when created). Leave `负责人` empty until an Agent or person claims it (unless explicitly assigned).
4. **Report Back:** Return the clickable Feishu Base link, created `record_id`, and (if created) the Feishu PRD Doc URL. Leave it unclaimed unless separately authorized to take it on.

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
     --format ndjson --as user
   ```
2. **Filter Eligible Items:**
   - Exclude `PRD 状态 == 已废弃`.
   - Exclude `执行进度` in `Doing`, `PR Review`, `Done`, `Blocked`.
   - Exclude items where `负责人` is already non-empty (unless the user explicitly asks to take over a specific item or it is assigned to this Agent).
   - Prioritize by `优先级` (`P0 → P1 → P2 → P3`) and respect dependency notes in `里程碑` / `背景与目标`.
3. **Acceptance before claim.** For browsing only, return the list and stop. Otherwise read the full linked PRD and existing record first. Confirm the current acceptance and bind the PRD reference. For PRD-only, stop here. Complete T0.5 before design and check that the shared gate finds no remaining research gaps. For plan-only, deliver the plan without a claim. Require implementation authority and explicit claim permission. Only then re-verify availability and acquire the lock.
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
   - Recheck the shared gate and hand off within its limits to **`noraflow-start`** (L2/L3) or **`noraflow-build`** (L1).

---

## Mode 3 · Sync Execution Status Back to Feishu Base (Called by `noraflow-spec` / `noraflow-build` / `noraflow-ship` / Anytime)

Only with authorization for this update and verified current ownership, when a tracked item — identified via EITHER `openspec/changes/<change-id>/meta.yaml` (`ticket.system == "feishu"`) OR the PR body / commit trailer `Feishu-PRD: <project>:<table_id>:<record_id>` — transitions phase, load `<base_token>` from `~/.config/noraflow/prd-registry.yaml` and update its Base row cleanly via `lark-cli base +record-batch-update --as user`:

| Lifecycle Event | Fields to Update |
| :--- | :--- |
| **Spec approved (`noraflow-spec` Step 5) / Branch created (`noraflow-build` Step 1)** | `PRD 状态: ["已定稿"]`, `OpenSpec Change ID: "<change-id>"` *(omit on L1)*, `进度备注: "分支 <branch> 开发中"` |
| **PR opened (`noraflow-ship` Phase A)** | `执行进度: ["PR Review"]`, `PR / Issue 链接: "[PR #<num>](<pr_url>)"`, `OpenSpec Change ID: "<change-id>"` *(omit on L1)*, `进度备注: "PR #<num> 待审 · <short evidence>"` |
| **PR merged (`noraflow-ship` Phase B)** | `PRD 状态: ["已定稿"]`, `执行进度: ["Done"]`, `进度备注: "已合并 main (<short-sha>) · PR #<num>"` |
| **Blocked** | `执行进度: ["Blocked"]`, `进度备注: "阻塞：<reason>"` |
| **Abandoned (`noraflow-ship` Phase C)** | `PRD 状态: ["已废弃"]`, `执行进度: ["Todo"]`, `负责人: null`, `决策变更 / 放弃原因: "<reason>"` |
