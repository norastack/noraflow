# EV 实证与 EP 防复发

## EV · 先定判据，后看结果

通过测试后仅在获准的 Verify 收尾更新一次地图。独立评审不写入。Go 变更按 [Code Map](code-map.md) 复查新增符号、旧名、入口、反向调用与引用、候选实现及受影响的验证项。复核是否已有同类接口以及新建理由。代码地图只作导航，不能取代 FeatureMap、T3 或运行证据。

Go 变更沿用调研时选定的[检查项与反例](go-development.md)。评审者按调用路径核对接口、故障、恢复和文档示例，结果放进已有的验收行。只给出覆盖率或静态检查结果时，运行行为仍待验证。

从用户确认的规格独立列出 required（编号映射到 runtime、static 或 manual）和 critical。不得按已有报告裁剪必需项。把 PR 模板中的每一行同时作为手工核对清单。跨服务行为要观察真实接入、持久化或清理结果。静态可达性、生成预览、旧版本报告分别只支持其本身结论。涉及安全、权限、一致性、并发、回收和恢复的承诺必须有能推翻它的反例。

在批准的隔离副本注入故障或使用旧实现。同一独立断言必须按预先写下的信号失败，恢复后通过。编译失败、缺环境或错误实现仍绿都不能充当反例。手感用相同环境的样例和人工决定。缺项时列原因、责任人与补测方法。

新证据包在顶层和各必需行同时绑定 PRD 版本 `version` 和候选代码修订 `revision`，逐行核对。只有顶层与所有行都省略 `version` 才能按旧格式读取。不得混用新旧记录或删除版本字段来放行过期证据。生产要求使用候选实现的直接证据 `origin=production`。演示或知识示例的结果单列为参考，不能用于满足生产要求。无分析器或无法执行的必需项记 not-run 并说明原因。

按下例向 `python3 -B gate.py proof` 传标准输入。四种状态为 pass、fail、not-run、n/a，后两种给 reason。人工通过行另需 confirmed_by。逐条核查原始输出与语义，脚本只校验结构和匹配关系。必需项失败或缺失阻止 verified 与 ship。

```json
{"version":"v1.0","revision":"candidate","required":{"AC-1":"runtime"},"critical":["AC-1"],"rows":[{"id":"AC-1","version":"v1.0","origin":"production","revision":"candidate","kind":"runtime","environment":"isolated","input":"same key twice","expected":"one debit","actual":"one debit","command":"test_retry","status":"pass","proof":"ledger.log","control":{"signal":"duplicate debit","observed":"duplicate debit","failed":true,"restored":true,"proof":"red-green.log"}}]}
```

## 正向复盘 · 先提候选

验收或回顾时，复查 T0.5 的可复用成果清单和新增发现。按[调研成果归属](routing.md)拆开运行时代码、库专用接入、通用范式和业务选择。逐项向 `python3 -B gate.py candidate` 传入候选事实，用实测修订和反例复核归属。若建议位置变化，重新核实送审范围。举例，拖动时的项目参数归业务规格，区分拖动位移和释放缓动的通用方法可提给 Invar。

```json
{"domain":"knowledge","source":"release-model","hypothesis":"将拖动映射与释放减速分开验证，避免误改拖动阶段","scope":"无回弹的单轴释放","revision":"sample-v1","evidence":"sample/drag-trace","authorized":false}
```

- `business` 归产品，`process` 归 NoraFlow，`knowledge` 归 Invar。`framework`、`wiring` 和 `boundary` 按绑定范围确定责任仓与目录。记录发现原因、假设、复用边界、证据与修订。项目阈值和私有材料留在原项目。
- `propose` 只在对话里建议。`review` 只表示可送审。命令不会写入或升级成熟度。核实具体目标与写授权后才可变更个人、全局或其他项目资产。
- Invar 的 Candidate 经实现、版本、适用性、限制和许可复核后才是 Reviewed。Validated 需指定环境与修订的预期及实测，Reusable 另需维护方式和可重复回归。过时的 Deprecated 要指明历史范围与替代建议。收藏、观看和推荐都不能自动升格。

## EP · 按已确认根因核对独立事件

发现问题立即记录，未获写入授权时先保留在对话。获准后在当前变更或既有工单保存 [事件记录](../../../templates/prevention.json.tmpl)，从 meta.yaml 和 PR 引用。恢复、调试、评审、CI 失败和合并后检索历史事件。将相关事件按时间排序，当前事件放最后，向 `python3 -B gate.py incidents` 传 JSON。人工核实独立性，使用稳定的原始任务或事故编号和证据。同一问题的尝试与重跑沿用原编号。若多次导入产生别名，共用同一份原始证据的编号归为一件，复验沿用最早的编号。证据不够先待归因。

- 根因由 rule（违反的约束）、condition（发生条件）、gap（失效防护）确定。首次普通缺陷也要保存修复前后对照和回归用例。第二次独立复发即治理。首次严重安全、权限或数据一致性问题填 severe=true，立即阻断交付。已有规则漏检填 missed=true，修复原机制并提供 miss_cause。返工轮次、三次尝试止损分别统计。
- 先通过类型、接口和依赖方向限制错误，再考虑共享入口与框架、确定性生成、自动检查和回归测试。process 归 NoraFlow Skill 和对话回放，business 归业务 OpenSpec 和断言，framework 归 gobase、controlplane 或本仓共用模块，wiring 归所属 PatternPack，boundary 归项目 .invar 或 Invar 通用分析器。无法可靠判定时 manual 归规范卡或 Playbook，记录原因、适用范围与复查条件。人工或流程兜底填写 fix.automation_limits 说明为何不能自动化。AGENTS 仅保留入口。
- 明确责任仓、负责人、措施及执行阶段。跨仓或全局改动先对齐影响并获得授权。未授权标 pending-approval，分开报告当前修复与治理，禁止擅改全局规范。每个原场景都要复验并保留证据，错误样例被拒或无法构造，合法样例仍通过。严重项另需 review 和 residual_risk。提醒、待办、单次修复或重跑不能关闭治理。
