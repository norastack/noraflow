# agent-accounting Specification

## Purpose

区分主会话和可归属的子任务消耗，让任务总量不重复计入继承的上下文记录或工作者回执。历史记录缺失时展示覆盖范围和已知小计。

## Requirements

### Requirement: AGT-1
NoraFlow SHALL 满足 Codex 按派生关系与根轮次统计子任务，排除复用线程时的旧用量重放。

#### Scenario: AGT-1 子线程重放上一轮累计值
- **WHEN** 子线程重放上一轮累计值
- **THEN** 本轮只算新增请求

### Requirement: AGT-2
NoraFlow SHALL 满足 Claude Code 区分主链与子链，同一请求和父级回执不叠加。

#### Scenario: AGT-2 主回执与子明细同时存在
- **WHEN** 主回执与子明细同时存在
- **THEN** 同一次请求只计一次

### Requirement: AGT-3
NoraFlow SHALL 满足 查询主、子、任务总量与覆盖状态，多轮、嵌套、缺失、迟到和重复刷新保持一致。

#### Scenario: AGT-3 子任务晚于主任务结束
- **WHEN** 子任务晚于主任务结束
- **THEN** 补齐后再次查询不重复累计

### Requirement: AGT-4
NoraFlow SHALL 满足 兼容既有本机库与 P4，完成双端原生试验和回归，保持隔离和权限。

#### Scenario: AGT-4 旧数据缺少子任务依据
- **WHEN** 旧数据缺少子任务依据
- **THEN** 保留主统计并标明覆盖
