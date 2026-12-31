# workflow-guidance Specification

## Purpose

让直接调用阶段和统一入口遵循相同的验收与交付约束，减少重复指令并按需加载专项操作说明。保留各阶段的职责和停止位置，确保独立入口也能找到共享协议。

## Requirements

### Requirement: AUD-1
NoraFlow SHALL 满足 逐组核对重复候选，区分 Markdown 结构和指令，保留有效正文与保护项。

#### Scenario: AUD-1 正文旁出现表格排版和空引用
- **WHEN** 正文旁出现表格排版和空引用
- **THEN** 只将正文作为候选

### Requirement: AUD-2
NoraFlow SHALL 满足 合并重复规则，保留各阶段直调和按需指南，减少入口正文与加载量。

#### Scenario: AUD-2 用户直接调用一个阶段
- **WHEN** 用户直接调用一个阶段
- **THEN** 可从入口读取共用验收和执行规则

### Requirement: AUD-3
NoraFlow SHALL 满足 验收和交付可检查已有变更，沿用原任务约束，不自动修复和越权交付。

#### Scenario: AUD-3 已有任务尚未完成
- **WHEN** 已有任务尚未完成
- **THEN** 验收和交付都不转入编码

### Requirement: AUD-4
NoraFlow SHALL 满足 两个客户端加载并运行精简后的入口，复跑同口径审计、行为对照和完整回归。

#### Scenario: AUD-4 从两端加载相同任务
- **WHEN** 从两端加载相同任务
- **THEN** 原有停点与限制一致
