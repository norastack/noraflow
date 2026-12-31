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

先按[执行协议](../noraflow/references/execution.md)运行 `workflow.py`。只交付获准的需求记录，不写生产代码。涉及飞书时另行核对权限。

## Default path · Conversation, existing source or authorized local record

Use the saved [Code Map](../noraflow/references/code-map.md) only as context. Do not update it in the PRD stage. Capture the observable entry and caller without changing the graph.

For [Go changes](../noraflow/references/go-development.md), record the caller and observable contract in the existing acceptance rows. Separate required recovery and compatibility from suggested tests or implementation choices.

1. Check actual facts and any supplied PRD, Issue or spec against project, change, scope and revision. Use [dialogue and demo guidance](../noraflow/references/dialogue.md) when clarification helps. Keep unconfirmed drafts in conversation.
2. Verify an existing decision or present the complete numbered acceptance draft for confirmation. Once confirmed, save or cite the [versioned PRD](../../templates/prd.md.tmpl) in the authorized location. Use the existing source where possible. A small bug can use a compact record. Preserve history and unresolved decisions separately from commitments.
3. Return the matching `prd.ref` and approval basis. PRD-only ends here. No Feishu registry, credentials, files, tickets, research or planning are required to deliver in conversation. If authorized to continue, run the shared gate again for T0.5, then route within the current scope.
4. 只在用户要求飞书操作时读[飞书指南](references/feishu.md)。建档用 Mode 1，浏览与认领用 Mode 2，状态同步用 Mode 3。浏览、写入、认领和同步分别核对权限与当前负责人。工单状态不能代替验收或实施许可。
