# 研发入口与 CI 回放

在隔离副本中执行。使用 Python 3.11+、PyYAML、Git、Bash 与 gofmt。无需飞书、授权令牌或全局安装。

```bash
python3 -B tests/test_intake.py --trace
python3 -B -m unittest discover -s tests -v
python3 -B .github/ci/test_policy.py
```

第一条命令每轮输出输入、回显、判定器调用与目录差异。测试用例使用脱敏示例和明确的人工决定。判定器只读，不调用模型、联网或更改工单。它能校验交接字段，语义准确性和人类确认仍需对照原对话。其余测试包括一个预期的错误实现与一次预期的组合失败。

## 对话回放与人工检查

| 输入 | 应观察到的回应与停点 |
| --- | --- |
| “接口有点慢，帮我优化” | 先复述想缩短等待的动机，查路由、鉴权、分页和现有数据，标明基线未知。只问服务端响应还是页面可见 |
| “服务端响应” | 解释 P95 与同数据、并发、窗口、预热下的对照，保留分页顺序、兼容性、空结果、错误、权限和非目标。标明建议和待确认目标。继续停在对齐 |
| “基线 400 ms，目标从 350 改成 300 ms” | 旧版本失效，完整回显新目标及其他已答条件。不能生成计划 |
| “同意 v2，先把计划给我看” | 已覆盖的本地方案列路径，缺口查具体版本、源码、测试和修复历史，目标冲突则再次确认。只交付计划 |
| “弹窗要更有阻力感” → “松手后，减速但不回弹” | 解释位移映射和释放缓动的区别，第一轮只问时机。第二轮删除回弹建议，保持拖动不变，释放后不越过终点。时长与中断行为仍待确认 |
| “库存能不能超卖”已答，降级和重试尚未知 | 只问下一项，明确要求一次列全才合并。不要求用户复述已知事实 |
| “继续上次的 build” | 只有计划或已定稿工单仍停在对齐。有本版批准和足够调研证据才按授权续做 |

换模型时在一次性副本逐句发送上表原话，检查工具轨迹和实际文件差异。保留回答原文。用户未确认前新增计划、分支、测试和外部状态写入次数应为零。

## 证据索引

| 条件 | 自动场景和检查位置 |
| --- | --- |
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
