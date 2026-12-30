# 调研成果归属

单独调研仓库、研发中的 [T0.5](research.md) 和[验收复盘](evidence.md) 共用此表。先按用户的问题报告发现，再列出值得复用的部分。**一条候选只解决一个问题，只有一个维护位置。** 同一来源可以支持多条候选，共用证据链接。

## 先判断谁需要这项成果

1. 查看本仓现有实现、调用方、失败测试和已选 Invar 规范。对于 Go 公共能力，按需查 [gobase](https://github.com/norastack/gobase) 和 [controlplane](https://github.com/norastack/controlplane)。标明已发布、已验证、仅规划或无法核实。旧 `goutils` 仅供历史参考。
2. 分清运行时代码、接入方式、通用知识和可自动检查的约束。去掉库名和 API 后仍适用的原则才适合交给 Invar。已有合适资产时引用它，记录还缺什么。
3. 结合证据选 `domain` 和适用范围 `binding`。在本 Skill 目录用 `python3 -B gate.py candidate` 逐项核对。命令从标准输入读取单条 JSON，按声明的事实分流，不猜测库名、真实性或写入权限。

| 发现 | domain | binding | 维护位置 |
| --- | --- | --- | --- |
| 多个 Go 服务能共用、需要运行时执行的逻辑 | `framework` | `go` | 满足下方条件才建议 `gobase` |
| K8s API Server、Controller、存储装配的公共实现 | `framework` | `kubernetes` | `controlplane` |
| 只有本项目需要的内部实现 | `framework` | `project` | `project/internal` |
| 与库 API 或版本绑定的模板、规范卡、接入说明 | `wiring` | `gobase`、`controlplane` 或 `project` | 提供方的 `invar/` |
| 多种实现都能复用的装配骨架或注册步骤 | `wiring` | `generic` | `Invar/packs` |
| 约束某仓自己的导入、分层和绑定 | `boundary` | `project`、`gobase` 或 `controlplane` | 该仓的 `.invar/` |
| 可可靠判定、有正反例的跨框架检查机制 | `boundary` | `generic` | Invar 通用分析器 |
| 跨框架原则、取舍、需要人工判断的经验 | `knowledge` | 省略 | Invar 规范卡或 Playbook |
| 产品策略、领域协议、具体参数与回归断言 | `business` | 省略 | 所属产品规格、代码和测试 |
| 调研顺序、验收证据、评审或交付方式 | `process` | 省略 | NoraFlow 的 Skill、模板或回放测试 |

`project` 指实际归属项目，输出时写明仓名。前三类技术归属（`framework`、`wiring`、`boundary`）若不清楚绑定对象，省略 `binding` 只能得到责任类型和 `propose`，不能送审。未知类型、非法组合和缺少必要事实返回 `unattributed`，先核实再分类。故障治理另按 [EP](evidence.md) 处理，保留其 `manual` 等分类。

## 判断 Go 代码能否提给 gobase

- 先说明标准库或上游客户端还缺什么。仅改函数名、转发命令或集中所有驱动配置时，优先直接用原有 API。
- 在 `consumers` 列出已核实的独立使用场景，建议用“仓库/调用点”标识。同一用途的别名、规划中的仓库和间接依赖不算。判定器只做字符串去重，独立性由调研者核实。
- 至少两处独立使用场景，或 `reuse_evidence` 指向已验证的公共价值，例如跨驱动的故障与回收对照。否则先留 `project/internal`，只提案。选中 gobase 也只表示可以讨论归属。
- 评审时核对来源修订、许可、API 兼容性、依赖成本、维护人、失败语义与回归。用最小消费者检查传递依赖和真实行为。例如仅接入 PostgreSQL 不应引入 Kafka。Invar 的外部包静态检查不能替代数据库故障测试。
- 指定版本的用法跟随提供方的 `invar/manifest.yaml`。消费方用 `.invar/dependencies.yaml` 显式选择规范，在 `.invar/dependencies.lock` 固定修订，自己决定运行测试。通用引擎无需硬编码提供方路径或版本。

## 示例 · 从一次 SQL 连接调研得到多条候选

以下输入为示例。实际调研应替换为已核实的来源、版本和调用点。

```json
{"domain":"framework","binding":"go","source":"sample/db.go","revision":"v1.2.0","hypothesis":"限时探活失败后释放连接池","scope":"database/sql 初始化","consumers":["service-a/store","service-b/worker"],"evidence":"sample/db_test.go 的故障用例","authorized":false}
```

同一来源还可能包含以下发现。只保留有依据的行。

| 发现 | 建议位置 | 需要验证的反例 |
| --- | --- | --- |
| 探活失败释放连接池 | `framework/go` → `gobase` | 连接失败后仍有活跃连接 |
| 特定版本的 sqlpool 如何注入 Connector、注册 Close | `wiring/gobase` → `gobase/invar` | 生成结果引入无关驱动 |
| 配置校验后再开资源，部分失败时逆序回收 | `knowledge` → 先查 Invar 已有两阶段装配规范 | 第二项初始化失败，第一项没有释放 |
| 禁止基础包导入产品层 | `boundary/gobase` → `gobase/.invar` | 引入产品 API 后检查仍通过 |
| 租户分库、迁移时机、Kafka 消息幂等、Redis 撤权 | `business` → 对应产品 | 跨租户读取或重复执行 |

## 每次调研的交付格式

在结论后附 **可复用成果清单**，每项写明“发现和来源修订 → 建议仓库与位置 → 适用与不适用条件 → 依赖和维护成本 → 如何验证 → 当前状态”。没有合适候选时说明原因，例如标准库已满足需求。只读调研到此结束，无需为此创建 PRD、分支或工单。

`source`、`hypothesis`、`scope` 和 `domain` 必填。默认 `propose`。只有针对该目标明确允许送审（`authorized: true`）、`revision` 与 `evidence` 齐全且归属明确时才可返回 `review`。这两个状态都不写文件、不复制上游代码、不授权跨仓提交，也不代表 Invar 知识成熟度升级。进入实施后在证据包引用原清单，只更新实测结果、适用范围和待办。
