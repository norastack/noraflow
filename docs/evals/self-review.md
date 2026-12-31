# NoraFlow 自评审与精简

审查基线为本地包含 P4 的工作区快照。采用 [pstack 固定版本](https://github.com/cursor/plugins/tree/af458a9b16b38f5777f6961c27cd628910380dfa/pstack) 的 No Prose、Refactoring、Interrogate 和 Eval 方法，先核对指令用途和独立入口，再重放实际失败场景。未调用外部工作流。

## 评审发现

| 级别 | 已复现的问题 | 处理与复验 |
|---|---|---|
| Major | 在已启用工程证据协议、主任务为 feature 的变更中，直接验收、交付和跟踪 PR 都被视为更换主任务，无法进入相应阶段 | [判定器](../../skills/noraflow/workflow.py) 区分当前检查和原主任务。验收不推进到推送。原故障复验和性能测量仍必需，未完成、审批缺失、过期或跨项目时不进入实施 |
| Major | Ship 一边禁止直推受保护分支，另一处又允许按字面请求绕过保护。Build 的全串行说明与 C 的已授权分派冲突 | [交付](../../skills/noraflow-ship/SKILL.md) 保留保护分支和人审要求。[实施](../../skills/noraflow-build/SKILL.md) 保留默认串行与获准后的隔离分派 |
| Major | No Prose 把排版行算成主张，还可能跳过以横线开头的真实表格内容、错误结束嵌套示例 | 按行过滤纯排版，保留原始行号。新增 [Markdown 反例](learning_replay.py)，验证嵌套围栏、空引用、表格、保护规则与重复行 |
| Minor | 七个阶段重复粘贴入口与证据要求，普通 PRD 也加载整份飞书操作细节 | [共用执行协议](../../skills/noraflow/references/execution.md) 集中维护。阶段只保留入口引用、专属职责和停点。飞书操作移到[按需指南](../../skills/noraflow-prd/references/feishu.md)，保留单独授权、身份复核和状态表 |
| Minor | 项目模板引用了两端均未安装的 invar-code-map 技能 | [项目模板](../../templates/AGENTS.md.tmpl) 指向实际存在的 Code Map 指南。未改写其他仓库中已生成的配置 |

## 58 处候选如何处理

重复以第一处为原文，仅统计后续出现次数。原扫描器统计的 35 处分隔线、7 处表格对齐行和 1 处空引用共 43 处，不是操作要求。保留排版，修正识别器。其余 15 处如下。

| 正文 | 重复次数 | 保留位置 |
|---|---:|---|
| 入口、验收与交接 | 6 | 执行协议开头和每一步 |
| 工程证据、原则和委派 | 3 | 执行协议的按需检查及相关专项指南 |
| 验收证据和防复发 | 4 | 执行协议和 evidence.md |
| Invar 工作区绑定 | 1 | 执行协议及各实际命令参数 |
| Major 处理 | 1 | Verify 的 Handling Findings，严重性摘要指向该节 |

没有删除安全、审批、资源或运行验证要求。直接引用和通用短语会在各技能重复出现。下面的零表示规范化整行未再匹配，不能推断所有语义相近的句子都消失了。

## 同口径统计

同一版 No Prose 扫描两个快照的默认路径。计算时包括新拆出的文件。字节数不是模型 token 数。

| 指标 | 改造前 | 改造后 |
|---|---:|---:|
| 默认范围内文件 | 63 | 64 |
| 总字节 | 202,091 | 189,578 |
| 正文候选行 | 853 | 826 |
| 完整重复正文行 | 15 | 0 |
| 8 份 SKILL.md 合计字节 | 79,868 | 56,966 |

| 变动文件 | 原字节 | 当前字节 |
|---|---:|---:|
| noraflow | 8,623 | 5,323 |
| noraflow-start | 7,781 | 7,365 |
| noraflow-prd | 12,303 | 2,301 |
| noraflow-spec | 9,668 | 7,912 |
| noraflow-build | 10,757 | 9,180 |
| noraflow-debug | 6,999 | 5,864 |
| noraflow-verify | 11,765 | 10,202 |
| noraflow-ship | 11,972 | 8,819 |
| references/acceptance.md | 9,333 | 9,403 |
| references/execution.md | 5,703 | 6,819 |
| references/teams.md | 4,893 | 4,575 |
| noraflow-build/references/tdd-worktree-and-invar.md | 5,443 | 5,181 |
| noraflow-prd/references/feishu.md | 0 | 9,783 |

## 行为对照和接入

用[临时 Git 仓库夹具](orchestration_replay.py)创建 feature 变更，严格校验、记录技术决定并完成清单。固定两个路由器的源码摘要、三个目标场景和七个负对照，用独立临时目录逐个调用 --repo，比较真实 next。旧版 7/10，新版 10/10。七个负对照覆盖只读评审、原任务续办、范围变化、跨类型误切、插问、项目不符和仅计划。该对照衡量判定器行为，不代表所有自然语言请求的模型成功率。

Codex 当前会话和 Claude Code 均核对已安装技能、共享协议与本地回放。Claude Code 原生调用 /noraflow-verify 读到共享协议，定位示例中 lag 等于 10 时被错误拒绝。/noraflow 实测 No Prose 将 90 字节样例中两条相同提示标为一处重复，保留审批要求。两次都是只读。没有真实写入飞书、创建 PR 或合并。

从仓库根目录重算归档评分和本地回归：

```bash
python3 -B skills/noraflow/workflow.py < docs/evals/entry-review.json
python3 -B skills/noraflow/workflow.py --repo . --json '{"playbook":"no-prose","learning":{}}'
python3 -B -m unittest tests.test_intake tests.test_proof
```

后续只有能复现的问题才进入防护清单。若要进一步删减仍需工程判断的文字，应另做有代表性的多轮盲测，不能用整行去重或脚本回放替代。
