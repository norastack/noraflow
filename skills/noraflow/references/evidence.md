# EV 实证与 EP 防复发

## EV · 先定判据，后看结果

从用户确认的规格独立列出 required（编号映射到 runtime、static 或 manual）和 critical。不得按已有报告裁剪必需项。把 PR 模板中的每一行同时作为手工核对清单。跨服务行为要观察真实接入、持久化或清理结果。静态可达性、生成预览、旧版本报告分别只支持其本身结论。涉及安全、权限、一致性、并发、回收和恢复的承诺必须有能推翻它的反例。

在批准的隔离副本注入故障或使用旧实现。同一独立断言必须按预先写下的信号失败，恢复后通过。编译失败、缺环境或错误实现仍绿都不能充当反例。手感用相同环境的样例和人工决定。缺项时列原因、责任人与补测方法。

按下例向 `python3 -B gate.py proof` 传标准输入。四种状态为 pass、fail、not-run、n/a，后两种给 reason。人工通过行另需 confirmed_by。逐条核查原始输出与语义，脚本只校验结构和匹配关系。必需项失败或缺失阻止 verified 与 ship。

```json
{"revision":"candidate","required":{"AC-1":"runtime"},"critical":["AC-1"],"rows":[{"id":"AC-1","revision":"candidate","kind":"runtime","environment":"isolated","input":"same key twice","expected":"one debit","actual":"one debit","command":"test_retry","status":"pass","proof":"ledger.log","control":{"signal":"duplicate debit","observed":"duplicate debit","failed":true,"restored":true,"proof":"red-green.log"}}]}
```

## EP · 按已确认根因核对独立事件

发现问题立即记录，未获写入授权时先保留在对话。获准后在当前变更或既有工单保存 [事件记录](../../../templates/prevention.json.tmpl)，从 meta.yaml 和 PR 引用。恢复、调试、评审、CI 失败和合并后检索历史事件。将相关事件按时间排序，当前事件放最后，向 `python3 -B gate.py incidents` 传 JSON。人工核实独立性，使用稳定的原始任务或事故编号和证据。同一问题的尝试与重跑沿用原编号。若多次导入产生别名，共用同一份原始证据的编号归为一件，复验沿用最早的编号。证据不够先待归因。

- 根因由 rule（违反的约束）、condition（发生条件）、gap（失效防护）确定。首次普通缺陷也要保存修复前后对照和回归用例。第二次独立复发即治理。首次严重安全、权限或数据一致性问题填 severe=true，立即阻断交付。已有规则漏检填 missed=true，修复原机制并提供 miss_cause。返工轮次、三次尝试止损分别统计。
- 先通过类型、接口和依赖方向限制错误，再考虑共享入口与框架、确定性生成、自动检查和回归测试。process 归 noraflow Skill 和对话回放，business 归业务 OpenSpec 和断言，framework 归 goutils、controlplane 或本仓共用模块，wiring 归所属 PatternPack，boundary 归项目 .invar 或 Invar 通用分析器。无法可靠判定时 manual 归规范卡或 Playbook，记录原因、适用范围与复查条件。AGENTS 仅保留入口。
- 明确责任仓、负责人、措施及执行阶段。跨仓或全局改动先对齐影响并获得授权。未授权标 pending-approval，分开报告当前修复与治理，禁止擅改全局规范。每个原场景都要复验并保留证据，错误样例被拒或无法构造，合法样例仍通过。严重项另需 review 和 residual_risk。提醒、待办、单次修复或重跑不能关闭治理。
