# 模拟演练 · 跨仓变更评审

本页只验证[评审流程](../CROSS_REPO_REVIEW.md)。审批、版本 r1/r2、Invar 诊断和控制面结果都是模拟输入。实际运行的 OpenSpec 与 shell 命令只针对临时样例。所有结果均排除在联合验收、发布和交付指标之外。

## 从普通需求到本地草案

在隔离目录的 `feat/demo-short` 分支预演模式 A，工作目录为 `.tmp/f2/sample/`。工具为 OpenSpec 2.2.0 和 Bash。没有外部工单，没有 `.invar/`。仅使用测试目录中的 HOME，关闭遥测和更新检查。

| 阶段 | 输入、动作和实际观察 |
| --- | --- |
| start | `openspec init --tools none --no-animation --scope project`，新建 `add-short-label`。模拟 L2 兼容选项，让列表只显示短名称。旧调用者仍需完整名称。排除联网、发布和持久化 |
| spec | D1 默认打印一行 `name=demo`，D2 指定 `--short` 只打印一行 `demo`，D3 传 `--unknown` 时退出 2 且 stdout 空。设计让默认分支独立，任务 1.1 增加断言，1.2 实现选项。`openspec status --change add-short-label` 为 4/4，严格校验通过。合审仅作角色模拟 |
| build | `bash ../old-check.sh` 确认 D1、D3 通过。加入 D2 后 `bash check.sh` 返回 1，旧脚本对新参数退出 2。故意在试作版同时改默认分支和新分支 |
| verify → debug | `bash check.sh` 返回 1，D1 的进程虽退出 0，却输出 `demo`，`cmp` 报首字节不匹配。退给模拟标签工具维护者的任务 1.2。对照 `../baseline.sh` 和 `../failed.sh`，发现默认分支丢失前缀。`bash ../d1-check.sh` 单独复现，退出 1 |
| build → verify | 仅恢复默认分支，D1 单测返回 0。重跑下表全部检查，逐项核对规格、契约适用性、参数分支和回退范围 |
| ship | 输出下方草案，停在合并评审之前。无真实审批、PR、发布、归档或外部同步 |

### 本地交付草案（模拟）

**feat(label) 保留默认标签并增加短名称选项** · L2 · `add-short-label` · 规格 `openspec/changes/add-short-label/specs/label/spec.md`

| 场景或检查 | 命令 | 观察结果 |
| --- | --- | --- |
| D1、D3、D2 | `bash check.sh` | 脚本退出 0。依次为 `0 name=demo`、`2 空输出`、`0 demo`，按字节比较通过 |
| 语法 | `bash -n label.sh && bash -n check.sh` | 退出 0 |
| OpenSpec | `openspec validate add-short-label --strict --no-interactive` | 退出 0，`Change 'add-short-label' is valid` |
| Invar | 检查样例根目录 | 不适用，未启用 |

模拟复审确认 D1 缺陷已关闭，无其他发现。可提交人工评审。若旧入口输出变化，先撤下短名称调用，再恢复原脚本，重跑 D1、D3。无持久数据。此处仅列计划。

## 六组评审输入与处理

| 模拟输入 | 预期 | 本轮观察和人工决定 | 退回位置与补测 |
| --- | --- | --- | --- |
| L1 文档修正，无契约 | 可通过 | 本地链接存在，Invar 不适用，文档检查通过 | 无，保留合并评审 |
| 已有契约，MCP 未挂载，CLI 不可用 | 未运行 | 隔离 PATH 后探测不到 CLI，保持启用，阻止交付 | 目标仓维护者恢复工具，在目标仓重跑 `invar verify --profile task --base main`，附原输出 |
| 已有契约，报告返回 FAIL | 失败 | 输入 `FAIL errors=1`，按 Critical 退回，保留原诊断 | 目标仓维护者走 debug，补失败回归，修复后从 verify 首步重验 |
| L3 注册契约已改到 r2，仅有 r1 报告 | 请求复测 | 差集为 B1、B2 的 r2 两行，保留 r1 原结果 | S3 的 I4 用新快照验证受影响的行为及注册反例，核对 S2 的 C4 参考版本 |
| r2 读写通过，缺重复协调断言 | 仅退 B2 | 差集只剩 B2。保留 B1，B2 证据不足。补回已核实的模拟行后差集为空 | S3 的 I4 找回或补跑相同输入下的重复协调，核对稳定后写入次数及删除结果 |
| 旧程序可启动，存储编码有变 | 数据恢复待证 | 旧读新、备份恢复均未运行，不认可安全回退 | S2 的 C5 在隔离副本验证旧读新、备份恢复和相同请求，再审 L3 回退方案 |

### 重现版本不符和缺失行

先人工确认原报告的消费者、修订与每个必要断言。只有覆盖完整的行才能放进已核实清单。以下命令仅比较排序后的“场景 + 组合”键，无法判断报告内容或审批状态。

```bash
(
  export LC_ALL=C
  required() { printf '%s\n' 'B1 r2' 'B2 r2'; }
  comm -23 <(required) <(printf '%s\n' 'B1 r1' 'B2 r1')  # B1 r2, B2 r2
  comm -23 <(required) <(printf '%s\n' 'B1 r2')          # B2 r2
  comm -23 <(required) <(printf '%s\n' 'B1 r2' 'B2 r2')  # 空
)
```
