## Why

已有入口能判定阶段，但没有验证调试假设、评审结论与并行任务结果的统一协议。

## What Changes

- ENG-1 按任务选择工程原则。调试验证共同前提、三次失败止损，性能改进需可比实测。
- ENG-2 评审发现须复核并区分证实、待证和淘汰。只读不自动修复。
- ENG-3 C 下编排 Arena、Swarm 和 Interrogate，限制并发、冲突与重试。缺项和旧证据不能通过。
- ENG-4 双端加载相同的工作流，并以本地回放和实际宿主试验核对编排。

## Capabilities

### New Capabilities

- `engineering-teams` 工程原则与多 Agent 编排。

## Impact

沿用八个 Skill、现有审批和本地证据。仅在获准的任务中使用宿主原生委派工具。不配置新供应商、不自动发布、不建设 P4 平台。
