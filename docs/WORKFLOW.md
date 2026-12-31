# 从目标到下一步

Codex 选 `$noraflow`，Claude Code 用 `/noraflow`。例如“增加请求耗时指标，普通实现你决定，只做到本地验证”。B 默认单会话推进。`--hybrid` 保留主会话实施，只委派一位独立评审者。明确使用 `--auto` 或要求本任务高度自主才开启 C。恢复新会话时重新选择，默认 B。宿主和用户允许时 C 可委派，不保证并行，也不会自动推送。

主会话按[任务清单](../skills/noraflow/SKILL.md)选择流程。回答问题、调研或只读评审交付结论就停。普通变更在验收时一次确认目标、非目标、实施上限和普通技术委托。没有委托时沿用人工技术审批。L3 始终保留原人工决定。

## 例子

1. 用户说“查一下为什么请求超时”。入口选 bug-fix，终点 answer，只读调查。
2. 用户说“修复并本地验证”。重新核对复现权限和验收。用同一故障前后对照，不从旧的评审推断实施许可。
3. 调研后定为 L2。若用户明确委托，Spec 写设计和任务并严格验证。主会话保存返回的委托决定，按清单推进。改设计要重验，升级到 L3 需人工决定。
4. 中途问“为什么不加重试”时只解释。说“继续”后重新读取变更，核对代码与勾选项，回到首个未完成任务。证据过期则重新验证。
5. 本地验证是默认终点。核实用户当前请求后才能扩展到 PR 或合并。

## 本地回放

在 NoraFlow 仓库根目录，使用 Python 3、PyYAML、Git 和 OpenSpec CLI。纯 JSON 调用无需 PyYAML，读取变更用 --repo。

```bash
echo '{"playbook":"review"}' | python3 -B skills/noraflow/workflow.py
echo '{"playbook":"feature","questions":["希望如何观察请求耗时？"]}' | python3 -B skills/noraflow/workflow.py --auto
python3 -B -m unittest tests.test_intake
```

[执行协议](../skills/noraflow/references/execution.md)给出每个动作的处理方式。[恢复协议](../skills/noraflow/references/recovery.md)说明当前事实与历史状态的优先级。[回放](evals/orchestration_replay.py)在临时仓库验证委托、恢复、停点和真实交付检查。命令返回下一步，具体实施、进度记录、原始授权核对以及结果复验由当前会话负责。[交付策略](DELIVERY.md)另行核实实际候选。

## 工程判断和多 Agent

默认 B 在同一会话处理。只读评审给出证据后停止。显式 C 且已获多 Agent 授权时，主会话按实际宿主能力选择策略。Codex 使用原生子 Agent 工具，Claude Code 使用 Agent 或 Task。无需安装 pstack、配置额外模型或开放自动执行权限。

| 例子 | 如何执行 |
|---|---|
| `$noraflow 修复超时并复验原入口` | 定位根因。两次相同前提失败先反证，三次失败停止编辑 |
| `/noraflow 对比这段查询的性能，先测基线` | 只测获准的负载，固定方法和环境，不进入改造 |
| `$noraflow --auto 用 Arena 派两名 Agent 比较两种调度方案，只给结论` | 同题独立输出，按预先约定的指标交叉评判并复核综合方案 |
| `/noraflow --auto 用 Swarm 分给多个 Agent 检查各模块的资源回收` | 按依赖分片，完整覆盖，检查每份证据 |
| `/noraflow --auto 用 Interrogate 让两名 Agent 只读评审当前分支` | 分别找反例，主会话复核，按根因归并 |

每一步只读命中的[工程原则](../skills/noraflow/principles)。[专项证据规则](../skills/noraflow/references/engineering.md)涵盖复现、性能预算与评审结论。[分派、事件与恢复](../skills/noraflow/references/teams.md)说明如何隔离写入、等待工作者与处理失败。判定器校验提供的事实，真实工作区隔离、原生工具调用、超时监控、授权与命令复核由主会话负责。每轮最多 3 个在途工作者。切回 B 之前先停止原有工作者。任务切换后不恢复混合或 C 授权。

设计参考 [pstack 的固定版本](https://github.com/cursor/plugins/tree/af458a9b16b38f5777f6961c27cd628910380dfa/pstack)，沿用 NoraFlow 的审批、同版证据、资源限制和只读边界。策略不绑定厂商，独立评审不保证跨模型。[实测与回放](evals/engineering-results.md)区分宿主试验和脚本测试。

## 评测与持续改进

| 示例 | 输出 |
|---|---|
| `$noraflow 评估这次入口调整，看看会不会误触发开发` | Eval 固定旧版本、候选、任务、无关请求和通过条件，报告各组结果与回退 |
| `/noraflow 复盘这次调试，哪些经验下次还能用` | Reflect 区分可采纳的操作建议、拒绝理由、应交给程序检查的待办 |
| `$noraflow 最近总要提醒你先跑回归，查一下怎么防止复发` | Correct 归并重复来源并标明规则、责任位置、最高可行防护和复验依据 |
| `/noraflow 用 No Prose 审计当前项目的 Agent 指令` | 文件和字节清单、疑似重复、保护项、可替代项和消融候选 |

默认只分析或提供建议。无需额外斜杠命令。完成一个任务时可以直接附上反馈进入复盘。生成提示、调用外部模型、实际修改规则和发布有各自的权限边界。详见[复算命令](METRICS_AND_EVALS.md#5-在本地复算-p4)与[本次观测](evals/learning-results.md)。

## 独立检查已有变更

直接使用 Verify、Ship 或跟踪 PR 时，可以在 --repo 下保留原变更的主任务。返回的 source_playbook 决定故障复验、性能基线等要求。单独验收止于 verified，额外动作仍分别核实权限。参见[自评审、精简和对照结果](evals/self-review.md)。

## B、混合与 C 怎么选

| 调用示例 | 执行边界 |
|---|---|
| `$noraflow 修复这个时间边界` | 默认 B，单人完成和复验 |
| `/noraflow --hybrid 实现这个功能，独立复核并止于本地验收` | 主会话实施并复验，一名只读评审者检查实际修订 |
| `$noraflow --auto 检查跨模块迁移，按收益决定怎么分工` | 显式 C。规模小、确定性检查够用、共享写入或预计回报不足时串行。敏感评审、大型分片和争议设计按证据选择策略 |

两个开关互斥。自然语言明确要求混合或高度自主时，在本任务的每一步使用相应开关。新会话默认 B。任何模式都不能扩展业务范围、跳过 L3 或授予推送、合并、外部写入权限。

- [判定输入与预算](../skills/noraflow/references/delegation.md) 说明分工、估算、主会话预留和超限处理。
- [混合执行](../skills/noraflow/strategies/hybrid.md) 说明独立复核的停点与交接。
- [异步终态和保存点](../skills/noraflow/references/completion.md) 说明如何保存、取回和重验成果。只有原始授权允许保存时才启用。
- [验证记录](evals/adaptive-results.md) 区分原生测试、历史重放和合成反例。

主会话运行 workflow.py 取得订单，使用客户端原生工具发出、等待和停止工作。第三方控制器需要接入 completion.py 或 eval collect，不能沿用“取第一条结果”的逻辑。判定器可以拒绝新派单，无法强行中止已发请求或替宿主封顶账单。
