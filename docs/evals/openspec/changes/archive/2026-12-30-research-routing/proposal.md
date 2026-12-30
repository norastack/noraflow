## Why

调研一个 Go 服务会同时产生运行时代码、专用接入方式和通用设计知识。此前正常复盘只识别业务、流程和知识，遇到框架、接线或边界会丢掉归属。

## What Changes

- GB-1 · 用独立的 gobase README 描述规划和准入条件，当前不提供 Go API。
- NF-1 · 在单独调研、T0.5 与验收时用同一规则拆分发现并列出候选。
- NF-2 · 为 framework、wiring、boundary 区分本仓、gobase、controlplane 和 Invar。
- NF-3 · 保持已有候选和故障复盘兼容，授权只允许送审。

## Impact

范围限于 NoraFlow 入口、只读判定器、调研与证据交接。无运行时依赖变更，不调整产品或 Invar。
