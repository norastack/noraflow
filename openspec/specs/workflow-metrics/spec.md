# workflow-metrics Specification

## Purpose

在本机按真实任务记录上下文、交互、返工和交付质量，标明缺失样本，向持续改进流程提供调查依据。只在样本覆盖充分时比较同类任务，避免以节省用量替代质量验收。

## Requirements

### Requirement: MET-1
NoraFlow SHALL 满足 自动按已调用 NoraFlow 的宿主轮次采集上下文与交互，处理缓存、重复记录和缺失值。

#### Scenario: MET-1 同一轮多次调用入口
- **WHEN** 同一轮多次调用入口
- **THEN** 只算一次交互并合并最终用量

### Requirement: MET-2
NoraFlow SHALL 满足 按真实验证与返工信号汇总首次通过、最近验收及返工率，重跑不膨胀。

#### Scenario: MET-2 同一故障重复报告后复验成功
- **WHEN** 同一故障重复报告后复验成功
- **THEN** 记录一次返工，保留首次失败

### Requirement: MET-3
NoraFlow SHALL 满足 按同类样本比较前后窗口并给 P4 可审核的实验建议，不自动改规则或外发。

#### Scenario: MET-3 两组样本不足
- **WHEN** 两组样本不足
- **THEN** 报告覆盖与不足，不推广

### Requirement: MET-4
NoraFlow SHALL 满足 在 Codex 和 Claude Code 安装路径实测，隔离回放、隐私、停用与故障降级可验证。

#### Scenario: MET-4 采集被关闭或不可用
- **WHEN** 采集被关闭或不可用
- **THEN** 不影响原任务和验收判定
