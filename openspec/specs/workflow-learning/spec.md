# workflow-learning Specification

## Purpose

用可回放的对照实验评估工作流改动，从日常纠正中提炼防护措施，并通过消融验证指令的保留价值。保留负对照和失败样本，避免对没有证据的改动给出推广建议。

## Requirements

### Requirement: EVL-1
NoraFlow SHALL 满足 预注册任务、对照、负对照、随机盲包与阈值，按任务和模型配对，缺失与污染不得推广。

#### Scenario: EVL-1 遗漏一个预分配样本
- **WHEN** 遗漏一个预分配样本
- **THEN** 报告总数与缺口并暂停推广

### Requirement: EVL-2
NoraFlow SHALL 满足 提炼可持续的经验并按独立事件定级，关联预防机制和反例，未经授权不写回。

#### Scenario: EVL-2 重复导入同一错误
- **WHEN** 重复导入同一错误
- **THEN** 只计一次且不自动修改技能

### Requirement: EVL-3
NoraFlow SHALL 满足 逐条清点指令、保留约束，对完整、领域、最简三个版本重复消融并按证据给出建议。

#### Scenario: EVL-3 消融影响权限约束
- **WHEN** 消融影响权限约束
- **THEN** 保留约束并给出证据

### Requirement: EVL-4
NoraFlow SHALL 满足 四条任务流接入现有入口和 CI 回放，在 Codex 和 Claude Code 的安装目录实际核验。

#### Scenario: EVL-4 在两个已安装入口运行相同案例
- **WHEN** 在两个已安装入口运行相同案例
- **THEN** 返回相同的判定
