# 工程证据与改进循环

版本化变更默认 workflow.quality_version=1。适用的观测放在当前 workflow.py 输入顶层，不能用 diagnosed=true 代替根因证据。验证后将 workflow、review 和适用的 diagnosis、benchmark 原样放入交付回执，绑定最终候选。运行测试的输出需人工核对，判定器只检查结构和一致性，不认证来源。旧回执沿用原始检查。

## 故障与重试

按原始入口构造最小复现。优先选择能同时排除多个假设的观测，追到最早出错位置。诊断阶段仅查看现有事实或获准的复现。diagnosis 填 surface、command、failure、cause、evidence。failures 记录同一问题每次已失败尝试的 premise、gate、observed。中断时保留，不因换 Agent 清零。两次同前提同检查失败会返回 test-premise，先补 probe 的 premise、gate、command、prediction、observed、布尔 supported。反证后撤销仅依赖旧假设的本次改动并记录不同的 revised_hypothesis。L1 两次失败重新定级，第三次停止编辑，提交证据与待决问题。

测试先红后绿。reproduce 时按原 surface 和 command 重跑，把两字段与 revision、actual、passed 布尔值放在 diagnosis.after。入口、版本不符或故障信号仍在都不能通过。单元测试不能替代入口验证。

## 性能

measure-baseline 时收集真实慢路径和追踪证据。记录 benchmark.metric、unit、direction（min/max）、bottleneck、noise（同单位的实测波动）、可选 target。baseline 与 candidate 各填 revision、method、workload、environment、proof、correct 和 samples 数组。至少三次有效样本，固定方法、负载、环境和单位。先用快慢对照确认指标有效。measure 时只改一个变量，交错运行、检查错误率和资源代价。变化未超过噪声或未达承诺目标返回 reassess，撤销无效改动，保留有效但未达标的结果作下一轮参考。多轮实验在 benchmark 冻结 budget 和时间上限，attempt 从 1 递增，默认只做一轮。next-experiment 按 disposition 决定保留或撤回当前实验，保留原始基线与各轮证据，只在剩余时间、授权和次数内再试一个假设，耗尽时汇报差距。不能为了过门禁改目标。

## 评审

先从意图和候选独立列反例，再看他人报告。把完整 review 交给入口。独立复核之后才可把 review_passed 设为 true。空 findings 仅表示完成评审后没有发现，仍需所有验收证据。

```json
{"revision":"r2","findings":[{"id":"f1","root":"过期比较","location":"quota.py:5","kind":"runtime","severity":"major","expected":"True","actual":"False","command":"python3 -B boundary.py"}],"checks":{"f1":{"revision":"r2","verdict":"keep","reason":"第十个时钟仍拒绝","command":"python3 -B boundary.py","observed":"False","proof":"复跑输出记录"}}}
```

静态问题用 kind=static，发现和复核都记录同一 rule，附精确位置和违反约束的证据。不能核实的风险留在 pending，不以环境错误冒充缺陷。误报用 verdict=drop，保留 revision、proof、reason。critical、major 经核实后阻止交付，minor 汇报建议。review-evidence 补核实，reassess 重新判定是否获准修复。只读查看直接汇报。修复后从新修订重新评审，原结果不可照搬。
