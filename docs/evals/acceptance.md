# 研发入口与 CI 回放

在隔离副本中执行。使用 Python 3.11+、PyYAML、Git、Bash 与 gofmt。跳跃时序模型另需 Node.js，缺少时检查跳过项并记为 NOT RUN。无需飞书、授权令牌或全局安装。

```bash
python3 -B tests/test_intake.py --trace
python3 -B -m unittest discover -s tests -v
python3 -B .github/ci/test_policy.py
```

第一条命令只追踪结构化对话，逐轮输出输入、回显、判定器调用与目录差异。第二条还加载[生成器与时序回放](demo_replay.py)和[工作流场景](workflow_replay.py)。测试用例使用脱敏示例和模拟决定，不代表用户真实体验或授权。判定器只读，不调用模型、联网或更改工单。它能校验交接字段，语义准确性和人类确认仍需对照原对话。其余测试包括一个预期的错误实现与一次预期的组合失败。

## 可选的 Invar 联测

另需 Python 3.11+、Go、Git 和 `go-tool-guarded`。在 noraflow 根目录执行，`INVAR_BIN` 指向本仓之外、从本次 Invar 工作树构建的可执行文件的绝对路径。整个联测占用一个守护器名额，串行运行，无需另套测试锁。

```bash
go-tool-guarded python3 -B docs/evals/invar_replay.py "$INVAR_BIN"
```

[联测脚本](invar_replay.py)在临时项目通过 CLI 和 MCP 读取前端资产并核对引用版本及验证范围。另用 Go 生成两个适配器，检查缺少注册触发 `INV-ARCH-ORPHAN`、错误依赖方向触发 `INV-ARCH-HEX`。每次恢复后复查，最后运行两个实现的注册与兼容测试。此联测不验证浏览器手感。常规单测不会自动运行这一项。

## 对话回放与人工检查

| 输入 | 应观察到的回应与停点 |
| --- | --- |
| “接口有点慢，帮我优化” | 先复述想缩短等待的动机，查路由、鉴权、分页和现有数据，标明基线未知。只问服务端响应还是页面可见 |
| “服务端响应” | 解释 P95 与同数据、并发、窗口、预热下的对照，保留分页顺序、兼容性、空结果、错误、权限和非目标。标明建议和待确认目标。继续停在对齐 |
| “基线 400 ms，目标从 350 改成 300 ms” | 旧版本失效，完整回显新目标及其他已答条件。不能生成计划 |
| “同意 v2，先把计划给我看” | 先保存或引用已确认的同版 PRD。已覆盖的本地方案列路径，缺口查具体版本、源码、测试和修复历史，目标冲突则再次确认。只交付计划 |
| “弹窗要更有阻力感” → “松手后，减速但不回弹” | 解释位移映射和释放缓动的区别，第一轮只问时机。第二轮删除回弹建议，保持拖动不变，释放后不越过终点。时长与中断行为仍待确认 |
| “库存能不能超卖”已答，降级和重试尚未知 | 只问下一项，明确要求一次列全才合并。不要求用户复述已知事实 |
| “继续上次的 build” | 只有计划或已定稿工单仍停在对齐。有匹配的项目、任务、PRD、调研和有效审批才按授权续做 |

换模型时在一次性副本逐句发送上表原话，检查工具轨迹和实际文件差异。保留回答原文。用户未确认前新增计划、分支、测试和外部状态写入次数应为零。

## 四个场景的人工检查

每轮先核对原话、已有回答、下一项未知和工具轨迹。下面的参数都是示例。确认、调研、审批、实测各自留据，不能用某一步代替另一步。

1. **游戏**　按[逐轮示例](../../skills/noraflow/references/dialogue.md)追问土狼时间。先拒绝早按缓冲，再追问晚按容错，也要保留拒绝项。只读版本不能生成文件。授权 D1 后用同一输入切换开关，试晚按 100 ms 和早按 120 ms。0、80、160 ms、等号与多 1 ms 分别核对。等号示例算成功。主动跳后不能额外利用宽限，一次缓冲输入只能消费一次。用户说“看懂了”时不记录选择。明确选择后回显完整草案。调研建议增加边角修正时先解释，拒绝则维持原范围。
2. **前端**　“拖动更有阻力感”可能是拖动阶段的位移映射（Drag Mapping），也可能是松手后的缓动（Release Easing）。先问哪个阶段。用户选择“只要松手减速，不要回弹”后，保持同距离拖动的映射，比较释放速度、终点和重新拖动能否中断。通过[知识检索](../../skills/noraflow/references/research.md)找同版 Reference 与 Demo，获准后离线对比。用户手感未确认时单列 NOT RUN。
3. **后端**　“接口稳定一点”先查约束、调用链和现有指标。按未知项逐轮问负载窗口、延迟分位数、重复请求、超时、降级和观测信号。P95 是第 95 百分位延迟，阈值由用户决定。分别演练本地已有失败测试、上游只有成功路径、离线且证据不足。最后两种不能直接进入设计。用同组证据分别由单人和多人复核，未消解的版本冲突保持阻断。
4. **架构**　“以后方便扩展”先问下一种要支持的实现。再按需确认可改模块、依赖方向和兼容范围。用同一接口接入第二实现，并分别故意反向依赖、移除注册，核对各自的失败信号。恢复后复测两种实现和现有调用方。不支持或未运行的必需检查保留缺口，不能仅凭架构图验收。

## 证据索引

| 条件 | 自动场景和检查位置 |
| --- | --- |
| NF-01～04 | 对话示例配合 follow_up_and_demo、selection_is_independent、demo_isolation、jump_timing 核实追问、拒绝项、隔离及输入边界 |
| NF-05～08 | published_example_and_history、all_routes_stop_at_first_gap、production_research、multi_agent_revision_conflict 及八入口检查 |
| E2E-01～03 | workflow_replay 的模拟决策、test_proof 的 production_origin_and_version、knowledge_review_never_promotes、independent_incidents。另核实真实消费环境及人工验收 |
| AC-01 至 AC-05、IT-01 至 IT-03、CQ-01 至 CQ-03 | test_intake 的 interaction、revision_and_research，结合上表与[共用模板](../../skills/noraflow/references/acceptance.md)核对术语、测量条件和主观取舍 |
| AC-06 至 AC-08、AC-10 | direct_and_resume、all_entry_points、revision_and_research 覆盖机械例外、直接进入、旧版授权、改指标、只给计划、L3 复核 |
| R-01 至 R-03 | revision_and_research 覆盖本地证据、仅链接、完整记录、离线和版本错配。Invar 的 TestMCPStdioToolsFeatureMapAndHTTPBearerAuth 检查 T0 索引与展开 |
| AC-09、EV-01 至 EV-04 | test_proof 的 counterexample，移除幂等保护后独立断言观察到账本多记一次，恢复通过。拒绝缺反例、旧快照、无关失败和缺人工确认 |
| EP-01 至 EP-05 | independent_incidents，对照重复运行、不同根因、两次独立事件、未授权、严重问题和漏检 |
| CI-01、CI-02 | test_hook 使用部分暂存、无关错误文件、反向修复和格式错误，核对索引与工作树 |
| CI-03、CI-04、CI-14 | Invar 的 TestImpact、TestFullFeatureCoverage、TestNoDuplicateRace 和 test_policy 的 pr_history，覆盖移动、删除、嵌入、测试依赖、共享输入、旧边、缺图、缺基线、空差异 |
| CI-05、CI-06、CI-12 | shared_deadline 缩短时钟验证共享预算，job_contract 校验 5 分钟硬限。candidate_cannot_replace_validator、evidence_is_fail_closed 与 Invar 的 TestTimeoutStopsChild 检查失效路径 |
| CI-07 至 CI-11、CI-13 | test_delivery 的真实临时 Git 提交和故障注入，test_policy 的 job_contract、late_run、merge_recovery、release。两条 PR 分别绿，组合失败后恢复，旧结果、伪造批准、旧产物和错误摘要均不能放行 |

以上均为仓内验证。GitHub 执行器、远端必需检查、评审权限及真实交付仍须在获准接入的环境验证。详见[启用和回退](../CI.md)。
