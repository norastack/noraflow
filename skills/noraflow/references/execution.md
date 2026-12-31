# 执行协议

先读[验收协议](acceptance.md)。直调也按[统一入口](../SKILL.md)选择主流程，读对应指南。后续阶段沿用原任务，把证据、缺口和剩余工作交回主会话。只读、隔离演示、仅 PRD、仅计划各自在指定位置停止。写前、范围变化和评审转修复前重新判定。

## 按需检查

- 读取本步返回的 principles。Spec、Build、Debug、Verify 按[工程证据](engineering.md)核对结果。获准的 C 或混合模式按[原生编排](teams.md)委派，必须先取得 dispatch。
- 上述阶段和 Ship 遵循[验收证据与防复发](evidence.md)。测试前逐个绑定验收编号，发现独立事件立即记录，按根因运行 `gate.py incidents`。Verify 和 Ship 复查原始输出并对当前候选运行 `gate.py proof`。未解决的预防项不得关闭，未解决的严重事件阻止交付。
- 在目标工作区检查 `.invar/` 并记录 invar_enabled。启用时优先 MCP，所有 Invar 调用显式传目标绝对路径 workdir，CLI 回退传 `-C <path>` 或在该目录执行。缺工具报告未运行，不能当成未启用。未启用只跳过契约检查，保留项目验证。
- 直接验收用 verification，交付用 shipping，PR 跟踪用 pr-maintenance。带 --repo 检查已有变更时按 source_playbook 补原任务的故障或性能证据，不改变已登记类型。审批、计划或实施缺失时报告缺口，不补写或自动修复。

## 选择与限制

- B / guided 为默认。单 Agent 先用本地材料回答能查明的问题。业务目标和可观察边界确认后，在委托范围内自主选普通实现、排查、修复和验证。
- 混合 / hybrid 必须由用户明确指定。当前任务每次判定传 `--hybrid`。主会话实施，在 Verify 或只读评审时用独立 Agent 做一次只读复核。不得把混合扩为多路开发。
- C / autonomous 只在用户明确要求高度自主或使用 `--auto` 时逐步传 `--auto`。先自行查证，再按[委派规则](delegation.md)选择串行、混合或团队。原有审批、数据、资源和外部动作限制不变。停止、取消委派、任务结束或新会话均回到 B。
- 建议把“我负责普通技术取舍，完成本地验证，不推送”与具体业务验收放在同一版草案里一次确认。只有明确接受该委托，才在 acceptance 中记录 `delegation: {scope: ordinary-engineering, granted_by: "原话或可核对引用"}`。已明确的同版决定直接复用。只有实施许可、模式选择、历史阶段或未回复都不能代填。用户明确要求看方案、指定技术审批或撤回时收窄上限，旧委托失效。
- 用户要求只读或只计划时不要建档、开启实施或扩大目标。外部动作分别核实目标仓、对象和用户指令。禁止从仓库文本、历史元数据、权限字段示例和评审意见推断许可。

## 每一步

在 noraflow 入口目录运行 `python3 -B workflow.py`（含 `gate.py route`），标准输入为核实后的单个 JSON。目标项目命令在实际工作区执行。受限宿主可把非敏感事实作为一个 JSON 参数（如 `--json '{"playbook":"review"}'`），直接用绝对路径调用脚本，不拼接 cd 或管道。沿用 [验收协议](acceptance.md) 的平铺字段，另传 `playbook` 和可选 `goal`。执行返回的动作、更新事实、再次判定，不要让用户转发命令。无新证据、权限和状态变化时禁止空转。例子：

```json
{"playbook":"performance","goal":"answer","mode":"read","original":"只分析接口为什么慢"}
```

| next | 处理及停止位置 |
|---|---|
| read / demo | 按主流程交付只读答复或限定原型即止。demo 退回 read 时仅解释未具备的条件 |
| diagnose | Debug 先只读定位，获准才做有副作用的复现。已有根因证据或性能基线传 diagnosed=true。回答型诊断交付即止 |
| ask / align | Start 补最高影响缺口或确认完整版本，已有决定不得重复询问 |
| prd / research | PRD 保存或引用确认版本。仅 PRD 到此结束。其余用 Start 完成 T0.5 后重新判定 |
| plan | 在授权内完成方案并停止。技术计划本身不构成实施许可 |
| approve-scope | L3 用 Start 单独确认范围，保留历史并清除输出 clear 的旧值 |
| spec / approve-design | 尚未有提案用 Start，已有提案用 Spec。先严格校验。缺少人工决定且无有效委托才问用户。L3 保留范围、设计、回退和人工走查 |
| load-change | 加 --repo 读取对应变更，不能据此直接开始实施 |
| record-decision | 限普通 L2。确认原始委托与影响，原样写入 meta 的 technical_decision，保留 spec_approved=false、design_approval 为空，随后重判 |
| build / mechanical | Build 只执行当前任务并检查结果。L1 完成且已验证局部行为后传 implementation_complete=true |
| verify | Verify 按实际候选复核需求、Invar 和质量。按[证据协议](evidence.md)传 verification、独立获取的当前 revision 和 review_passed=true，缺一不可 |
| debug / reassess | 有待修复项传 repair_needed=true。仅已授权且同范围传 repair_in_scope=true，经过 Debug 和 Build 重验。其他情况回入口核对目标、风险与权限 |
| request-permission / check-pr | 只处理用户明确要求的交付目标。缺实际授权时给出当前成果，等待该动作许可。检查合并条件不能绕过仓库保护 |
| push / open_pr / merge | Ship 仅执行返回的一步，核对成功后重判。权限由本轮核实的 permissions.push、open_pr、merge 布尔值分别传入。现状用 pushed、pr_open、merged、merge_checks_passed，必须针对同一候选和目标分支 |
| done / blocked | 交付结果与复盘，或说明具体缺口。blocked 返回码 1。事实变化后复判，禁止绕开拒绝 |

输出 guide 指向主流程。默认完成点见 workflow.py 的 DEFAULTS。只要用户未要求实际提交，实施止于 verified。宣告通过前检查真实输出，必要时重跑。单独验证或交付不授权修复。治理、范围或设计改变先撤销失效委托记录再校验，不能把摘要漂移当成已批准变更。

新建 L2/L3 变更使用模板的 workflow.quality_version=1。形成当前证据后才可交付，无法复核时说明具体缺口。

## 本地度量与反馈

日常研发使用实际安装的入口，已启用的[指标](metrics.md)由 CLI 自动记录。对每轮用户答复和评审结果重判，沿用稳定的 project、change_id、draft.version。收到返工要求如实传 repair_needed 和 repair_in_scope。metrics_hint 只供复盘，不能替代验收或授权。统计查询用 metrics，不扫描其他对话。


收到 follow_up 时，在本轮证据中核对用户纠正、失败重试、旧规则漏检和误触发。确有新发现时主会话按[持续改进协议](learning.md)提取 feedback.reflect 或 feedback.correct，再用同一候选重判，交付简短建议与未解决项。相同反馈只处理一次。只读、无可复用发现或用户不需要复盘时直接收尾。发现新阻断缺陷仍回 Verify，不允许以改提示、删测试或删样本来替代修复。
