# engineering-teams Specification

## Purpose

让主会话依据可核实的故障、性能与评审证据组织工程任务，并在委派时控制写入范围、依赖和失败重试。每次集成都要重新核对实际候选的行为。

## Requirements

### Requirement: ENG-1
NoraFlow SHALL 满足 按任务选择工程原则。调试验证共同前提、三次失败止损，性能改进需可比实测。

#### Scenario: ENG-1 两次失败依赖同一前提
- **WHEN** 两次失败依赖同一前提
- **THEN** 先直接验证前提

### Requirement: ENG-2
NoraFlow SHALL 满足 评审发现须复核并区分证实、待证和淘汰。只读不自动修复。

#### Scenario: ENG-2 同一根因有多条报告
- **WHEN** 同一根因有多条报告
- **THEN** 保留独立复核依据和淘汰理由

### Requirement: ENG-3
NoraFlow SHALL 满足 C 下编排 Arena、Swarm 和 Interrogate，限制并发、冲突与重试。缺项和旧证据不能通过。

#### Scenario: ENG-3 两个任务写入重叠范围
- **WHEN** 两个任务写入重叠范围
- **THEN** 禁止并发写入

### Requirement: ENG-4
NoraFlow SHALL 满足 双端加载相同的工作流，并以本地回放和实际宿主试验核对编排。

#### Scenario: ENG-4 从不同宿主传入同一任务
- **WHEN** 从不同宿主传入同一任务
- **THEN** 执行相同权限与证据判定
