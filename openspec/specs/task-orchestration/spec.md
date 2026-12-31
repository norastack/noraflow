# task-orchestration Specification

## Purpose

将自然语言目标路由到合适的任务流程，在当前授权内持续推进，并在恢复时核对已有进度和验收依据。需求、风险或版本变化时重新判定下一步。

## Requirements

### Requirement: NF-1
NoraFlow SHALL 满足 默认 B，C 由用户为本任务明示。只读、仅方案、外部授权和 L3 边界保持。

#### Scenario: NF-1 上次启用 C 后开始只读任务
- **WHEN** 上次启用 C 后开始只读任务
- **THEN** 按 B 只读处理，不继承操作权

### Requirement: NF-2
NoraFlow SHALL 满足 同版普通 L2 经明确委托、设计和严格校验可实施。交付和本地一致，旧人工审批仍可用。

#### Scenario: NF-2 L2 委托绑定旧版本
- **WHEN** L2 委托绑定旧版本
- **THEN** 阻止实施和交付

### Requirement: NF-3
NoraFlow SHALL 满足 按目标选择主流程，按实际任务和当前证据恢复。中断、失效和返工可回放。

#### Scenario: NF-3 恢复已完成任务但证据过期
- **WHEN** 恢复已完成任务但证据过期
- **THEN** 回到验证阶段

### Requirement: NF-4
NoraFlow SHALL 满足 Codex 与 Claude Code 均能发现入口并读取配套脚本和流程。

#### Scenario: NF-4 从两个已安装目录发起同一请求
- **WHEN** 从两个已安装目录发起同一请求
- **THEN** 得到相同的任务计划
