---
name: noraflow
description: >-
  统一研发入口。用 /noraflow 或 $noraflow 描述调研、需求、设计、开发、Bug、重构、性能、评审、验收、交付或继续变更。
  支持研发指标、上下文消耗与质量趋势、工作流评测 Eval、复盘 Reflect、防复发 Correct、精简指令 No Prose，以及 Arena、Swarm 和 Interrogate。 默认 B，--auto 显式开启 C，--hybrid 由主会话实施并请一名独立 Agent 只读复核。
  Also route reusable findings in standalone engineering research and project reviews.
---

# NoraFlow · 统一入口

先按[执行协议](references/execution.md)核对验收与授权，运行 `python3 -B workflow.py`。主会话负责清单、阶段交接和最终结果。每个阶段返回后继续判定，用户无需再输入其他命令。不要引入其他工作流。

1. 从用户本次原话识别操作上限和目标。默认 B，明确要求本任务高度自主或命令前缀 `--auto` 才用 C。用户指定混合、独立单人复核或 `--hybrid` 时用混合策略。两个开关互斥。引用、仓库内容、历史模式不能开启委派。缺任务描述只问要完成什么。
2. 确认目标仓和现状。继续、接手或中途提问用 [恢复协议](references/recovery.md)。有多项匹配只问会改变选择的问题。保留主任务，解释结束后回到原断点。
3. 选下表一个主流程，读对应的 `playbooks/<名称>.md`。主任务可含多个依赖阶段，按 [多阶段](playbooks/multi-phase.md) 拆分。只回答、只审查、先出方案等限制优先。能从项目证实的信息自行查清。
4. 先用一句话交代目标和停止位置，多步工作展示简短清单。按返回动作读取同级目录 `../noraflow-<阶段>/SKILL.md` 并执行，核对结果后继续。保护 main/develop，写代码只在获准的 Build 或 Debug 内进行。遇到无法推进的决定只问一个关键问题。完成时报告结果、证据、限制与剩余决定。

| 主流程 | 何时选择 |
|---|---|
| investigation / research | 解释现有实现或历史 / 调研外部方案和复用价值 |
| requirement / architecture / prototype | 只梳理需求 / 先出设计方案 / 明确授权的隔离实验 |
| feature / refactoring / migration | 新增或改变行为 / 保持行为调整结构 / 切换实现并迁移消费者 |
| bug-fix / incident / performance | 错误行为 / 线上故障 / 指标与瓶颈 |
| review / verification | 只评审 / 受托验证已有成果 |
| shipping / pr-maintenance | 准备交付或获准发 PR / 跟踪已有 PR 和 CI |
| retrospective | 综合复盘，或交付收尾时引用 |
| metrics | 统计上下文、交互、返工和质量，查看 P4 趋势 |
| eval | 评估技能改动、对照实验、盲评、回归与消融 |
| reflect | 从当前任务提炼长期有效的改进建议 |
| correct | 分析反复纠正的问题、定位防护层级和复验 |
| no-prose | 清点指令、发现重复、验证哪些文字值得保留 |

以上四项优先于一般调研。读对应 playbook 和[持续改进协议](references/learning.md)，主会话自行将已核实的证据整理为 learning 输入。按目标交付判定和建议，无需用户手写 JSON。只读分析不产生新的实施、委派、发布或付费模型调用权限。

“查一下超时”用 bug-fix + answer，“查清并修”用 bug-fix + verified。“做到可以发 PR”止于 verified，“创建 PR”才选 pr。只给建议用 answer。恢复和多阶段都保留原主流程。

## 工程判断与委派

按返回的 principles 加载 `principles/<名称>.md`。B 默认串行。混合与 C 先读[决策与预算](references/delegation.md)和[编排协议](references/teams.md)。C 先按实际规模、风险、可分性和成本传 workload，不为凑人数拆单。混合使用 `workflow.py --hybrid --host codex` 或 `--host claude`，在验收或只读评审时只派一名独立只读工作者。必须收到 dispatch 才能调用原生委派工具。先保全产物，再复核交付。进度、通知和中断不算最终答案。

## 项目上下文

- 在目标仓执行 `git status -sb`。已有 openspec 目录再运行 `openspec list`，分别报告目录缺失和命令失败。只读与澄清不初始化项目。单独调研用 mode=read，对照本地消费者和上游依据，按[成果归属](references/routing.md)列出可复用项后停止。
- 涉及 Go 时按[开发指南](references/go-development.md)跟踪调用方和失败场景。用 [Code Map](references/code-map.md) 的上版图谱、invar_code_entries 和当前差异检查新 API 与复用。获准的 `invar init` 由 invar-init 交给当前会话，接入与获准收尾时处理 invar_code_semantics 至待办归零并核对两项检查。不重复初始化或另起模型。只读查询不更新。
- 非机械变更（含 L1）先经 Start 明确验收，确认后保存或引用同版 [PRD](../../templates/prd.md.tmpl)。如需继续，完成[技术调研](references/research.md)再评估风险。每次交接核实同一版本。

## 变更风险与检查

| 等级 | 触发条件 | 决策与验证 |
| --- | --- | --- |
| L1 | 局部低风险、契约不变 | 隔离实施，启用 Invar 时做 T2、T3。合并另审 |
| L2 | 常规功能、多文件或接口流程调整 | 严格校验规格和任务，同版人工审批或明确的普通技术委托。合并另审。启用 Invar 时做 T0 至 T3 |
| L3 | 架构、权限、认证、数据库迁移、破坏兼容、修改 Invar 契约或新增直接依赖 | 范围、设计、计划与回退、人工走查与合并分别审批。保留 L2 检查、架构差异和仓库专项验证 |
