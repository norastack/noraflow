# 共用入口 · 先读，再与用户对齐

从任意 Skill、工单、旧计划、评审转修复或调试进入，都先看本次请求与有效授权。以下判断优先于后续自动步骤。用用户的语言沟通，改变操作目的时重判。

## 1. 了解和讲解

- 单独调研项目用 `mode=read`，按[调研成果归属](routing.md)逐项判断并在对话中给出可复用成果清单。无需先启动变更。只读研究不构成实施或写入授权。

- 只读查看已有规格、历史、代码、调用方、测试、配置、日志、Invar T0 上下文和此前回答。分开记录原话、明确要求、已知事实及出处、推断和建议。只读诊断或评审交付发现即停。只准测基线时限于该次测量。
- 按[术语讲解与演示](dialogue.md)给出可纠正的专业描述，解释关键术语、场景、参数方向和副作用。按影响顺序每次只问一个未知项。用户明确要求列全时才合并。中途追问只解释该点，保留已答、拒绝、暂缓和当前待决问题，从原处继续。
- 确认前只在对话中展示草案。唯一可额外生成的是单独授权的隔离原型。禁止写正式文件、建分支或工作树、初始化 OpenSpec、认领或改工单、写计划或测试、生成项目骨架、执行草案中的提示词或改变外部状态。
- 机械简化仅适用于已授权的低风险 L1，位置与对象唯一、差异精确可比、无业务或设计选择，运行行为、接口、数据、权限、依赖和部署均不变。唯一按钮“保存”改“保存修改”可简化，手感微调、行为修复和一行权限修正都要对齐。其余检查仍有效。

## 2. 回显完整草案

有答案就更新，不重复询问。建议或试验值未被用户选定时不能列为要求。给出以下内容，最后请用户确认具体版本及授权范围。

- 版本、项目和变更标识、原话与动机、目标对象、用户场景
- 已查事实与出处、通俗复述、候选术语与专业表述、明确要求、推断、备选建议与取舍
- 范围与非目标，包含兼容性、数据、权限、扩展与资源限制。关联原型、参数及单位、选项状态和依据
- 已回答、未知项、相对上版的变化和影响。确认依据、交付物及授权上限分别记录

| 编号 | 场景与初态 | 操作或故障 | 可观察结果与阈值 | 边界、反例与失败信号 | 验证环境、方法或人工判据 |
| --- | --- | --- | --- | --- | --- |
| AC-1 | 正常 | … | … | … | … | … |
| AC-2 | 异常、边界或兼容 | … | … | … | … | … |

## 3. 确认、PRD 与恢复

用户明确确认本版验收后才保存或引用[版本化 PRD](../../../templates/prd.md.tmpl)。完整的旧 PRD、Issue 或规格核对后直接引用，缺项只补差异。小型缺陷可合并成一段，保留场景、边界、编号、版本、确认依据与授权。没有外部写授权时使用对话记录或获准的本地位置，不需要凭据。[noraflow-prd](../../noraflow-prd/SKILL.md) 的飞书操作仅在受托时执行。只写 PRD 时到此为止。

用下表理解当前记录，无需新增状态字段。先核对变化与历史，再核对本次批准依据。

| 状态 | 从现有记录判定 | 下一步 |
| --- | --- | --- |
| 草稿 | 无匹配的明确确认 | 继续对话 |
| 已确认 | 本版验收已获认可 | 在授权内保存或引用同版 PRD |
| 调研中 | 已绑定 PRD，允许继续，研究记录尚未覆盖所有 ID | [T0.5](research.md) |
| 需要修订 | 体验、范围、权限、数据兼容、性能或验收承诺变化 | 停止受影响操作，展示差异与完整新版，重新确认 |
| 可设计 | 本版依据充分，无阻断项 | 按授权交付计划或进入风险审批 |
| 被取代 | 新版生效后的旧版 | 保留历史，仅供追溯 |

恢复时核对项目、任务、版本、范围、编号、选项、参数、批准原话或链接以及当前请求。可以从原对话恢复完整依据。无法核实的历史记录回到对齐或补齐 PRD。保留原记录的 `stage`。已归档（`archived`）或放弃（`abandoned`）的变更只供查阅，禁止用旧审批恢复开发或生成原型。工单状态、同名任务、已勾选计划、工具成功、“看懂了”和沉默均不授予许可。

实质变化时先传 `changed=true`。保留旧版、变化摘要和未变编号，清除失效的验收授权、技术委托、technical_decision、方案审批及其版本、身份与引用，重判调研和验证。用户确认完整新版后，替换当前确认记录并移除变化标记。再次判定，先关联新版 PRD。沿用的证据需核对版本和范围后关联到新版。拒绝新增建议时保留原承诺，若原目标不可满足仍须说明缺口。纯实现取舍写入设计，按风险核对技术审批。

## 4. 只读判定器

各阶段按[执行协议](execution.md)调用 workflow.py。以下示例仅回放内部授权判定（`python3 -B gate.py route`，标准输入为 JSON），不替代实际阶段判定。判定器检查结构和匹配关系，确认人的身份、引用内容、语义一致性和实际授权需对照原始记录。工具缺失时按上文人工核对并披露缺口。判定失败或记录矛盾时保持只读。

下例用模拟确认和本地依据演示 `next=plan`。

```json
{
  "project":"sample", "change_id":"tune-jump", "tier":"L2",
  "options":{"late":"accepted","early":"rejected"},
  "draft":{"version":"v1.0","scope":"jump:late","ids":["J-1"],"selections":["late"],"parameters":{"late":{"value":100,"unit":"ms"}}},
  "acceptance":{"project":"sample","change_id":"tune-jump","version":"v1.0","scope":"jump:late","ids":["J-1"],"selections":["late"],"parameters":{"late":{"value":100,"unit":"ms"}},"confirmed_by":"第 6 轮明确确认 v1.0 并要求先看计划","authorization":"plan"},
  "prd":{"project":"sample","change_id":"tune-jump","version":"v1.0","scope":"jump:late","ids":["J-1"],"selections":["late"],"parameters":{"late":{"value":100,"unit":"ms"}},"ref":"对话第 7 轮 PRD v1.0"},
  "research":[{"project":"sample","change_id":"tune-jump","version":"v1.0","ids":["J-1"],"kind":"local","depth":"R0","revision":"sample-v3","evidence":"jump.js canJump","tests":"jump.test.js boundary and double jump","limits":"单人固定步长"}]
}
```

- `mode=read` 或 `read_only=true` 只答复。术语追问用 `mode=explain`，带上 `answers`、`questions` 和 `options`。恢复时保留 `acceptance.answers` 和 `acceptance.pending`。未解决项与当前问题合并，传 `questions=[]` 也会继续追问。答复后更新已答和待决记录。演示用 [mode=demo](dialogue.md)。常规工作用 `mode=work`，按优先级传 `questions`，用户明确要求才设 `batch_requested=true`。收到 `ask` 仅问返回的问题，`align` 展示草案并等待。
- 顶层传 `project` 和 `change_id`，可先用稳定任务标识，无需提前创建 OpenSpec。正式建档时核对同一身份。L2/L3 交接使用 [meta.yaml](../../../templates/meta.yaml.tmpl)，L1 可沿用对话或工单。分别从当前草案、用户确认和 PRD 提取字段，不能从草案推定批准。三者的版本、范围、编号和可选的 `selections`、`parameters` 保持一致。选项状态用 `pending/accepted/rejected/deferred`，只提交明确选定的 `accepted` 项。`parameters` 的键须属于 `selections`，每个值包含数值 `value` 与单位 `unit`。
- 可在顶层、`draft`、`acceptance`、`prd` 用 `criteria` 记录具体验收条件。键须覆盖本版全部编号，值为非空说明或对象。同版各处条件必须一致。缺少可比记录时核对原始依据，不以编号相同推断目标不变。
- `acceptance.authorization` 取 `prd/plan/implement`。本次请求更窄时同时传 `prd_only=true` 或 `plan_only=true`。`prd` 只补齐或交付 PRD，`research` 只做 T0.5，之后在权限内再判。`blocked` 仅继续无关工作。`plan` 交付计划即止。上述停点均不允许认领、开发或提交 PR。
- 按实际影响填 `impacts` 列表。`permissions`、`auth`、`architecture`、`db_migration`、`breaking_compatibility`、`.invar`、`direct_dependency` 均需 L3。低报风险或 `tier` 与 `risk_level` 矛盾时停止，核对后重判。
- L3 设计或技术计划前，单独核对范围依据 `scope_approval` 和 `scope_approval_project/scope_approval_change_id/scope_approval_version`。收到 `approve-scope` 时保留历史，在当前交接中按 `clear` 列表清除失效审批。旧记录可从原始决定补齐对应字段。仅批准新范围时不得更新设计或回滚审批。
- 收到 `approve-design` 时先完成规格和任务。普通 L2 可按[执行协议](execution.md)用用户在本版验收时明确给出的技术委托，经严格验证后记录独立的 `technical_decision`。没有委托或 L3 走人工路径，核对 `approval_project/approval_change_id/approval_version`、`spec_approved=true` 和实际依据 `design_approval`。L3 另需 `rollback_approval`。
- 机械路径的 `mechanical` 要逐项核实 `unique/exact/no_choice/invariant` 均为 true 且无实际影响。只有 `build` 或 `mechanical` 才可按授予的范围写代码。工单、推送、合并、发布、全局或跨仓写入分别核对授权。
