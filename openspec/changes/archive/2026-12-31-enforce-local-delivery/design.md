## Decisions

接入验收编号与候选证据检查，维护分阶段 CI 和编辑钩子。验收以目标仓实际候选为准。可信工具与候选代码分开装载，CI 不调用模型。

## Validation

NoraFlow unit, policy and baseline selection tests。

## Rollback

保留原分支与已验证快照，恢复时成组还原工具、工作流和索引。不清理用户改动。
