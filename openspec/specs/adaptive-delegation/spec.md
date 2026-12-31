# adaptive-delegation Specification

## Purpose

根据任务的独立性、风险和可用预算选择执行方式，保证异步结果先被保存和复核，再进入交付。明确区分等待通知、已可验收的结果和中断状态。

## Requirements

### Requirement: AD-1
NoraFlow SHALL 满足 修正 Claude 分叉与通知计量，等待状态不能触发补修，实际终态才可验收。

#### Scenario: AD-1 工作者仍在运行时出现进度文本
- **WHEN** 工作者仍在运行时出现进度文本
- **THEN** 等待而不触发补修

### Requirement: AD-2
NoraFlow SHALL 满足 给主会话预留集成验证额度，提前保存工作者成果并在同版恢复，未覆盖的分片不能报通过。

#### Scenario: AD-2 剩余预算不足以覆盖集成和新工作
- **WHEN** 剩余预算不足以覆盖集成和新工作
- **THEN** 停止新增委派并保留结果

### Requirement: AD-3
NoraFlow SHALL 满足 默认 B，明确 C 后依据规模、独立性、风险选择策略。混合模式由主会话实施，一位只读工作者复核。

#### Scenario: AD-3 同一任务使用 B 或混合模式
- **WHEN** 同一任务使用 B 或混合模式
- **THEN** 仅混合模式在复核时派一名只读工作者

### Requirement: AD-4
NoraFlow SHALL 满足 精简订单、限制重复上下文，保留已有授权和双端计量。在两个安装入口实测。

#### Scenario: AD-4 通过两个客户端运行相同入口
- **WHEN** 通过两个客户端运行相同入口
- **THEN** 保留阶段限制和计量归属
