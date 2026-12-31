# 从验收记录到交付检查

在可信的 NoraFlow 检出中使用 `scripts/install-delivery.py <目标目录>`。Go 模块需加 `--go-map`。生成器保留不同内容的现有工作流。使用 `--check` 检查目标文件是否一致。提交之前先验证本机分支与实际工作树的钩子路径。

## 变更记录

1. 在 `openspec/changes/<change-id>/meta.yaml` 记录真实的项目、版本、范围、验收编号及批准依据。保留同版 PRD、调研、风险级别和回退方案。没有人工决定时记录缺口并停止交付。对应 `.noraflow/delivery.json` 的 schema 为 1，draft、acceptance、prd、research 与 approval_* 交给 `gate.py route`，verification 交给 `gate.py proof`。L1 可用已有 PRD 引用，L2/L3 以当前提案作为同版范围记录。归档后同步引用。
2. 每个验收编号有一行真实验证结果。记录验证方式、环境、命令、预期、实际输出和凭据引用。关键场景还要给出失败与恢复对照。启用 Invar 时保留 T3 原始报告并绑定 evidence_digest。不可从任务勾选或本地测试成功推断用户授权。
3. 在待交付项目根目录，核对暂存内容以后用 `python3 -I -B "$NORAFLOW_ROOT/scripts/verify-delivery.py" --project "$REPO_NAME" --revision-only` 获取索引摘要。摘要包含文件名、模式和 Git 对象标识，排除回执自身。把摘要写入 verification.revision 及其证据行。源文件、元数据、生成物或基线合并结果变化时需重审，不能直接复用旧验收。
4. 确认完整候选已在 Git 中，运行以下与远端同入口的检查。非 Go 项目省略最后一个参数。变量指向可信工具目录、GitHub 仓库名称与完整基线提交。PR 测试合并修订，main 比较上一修订。

```bash
python3 -I -B "$NORAFLOW_ROOT/scripts/verify-delivery.py" --project "$REPO_NAME" --base "$BASE_SHA" --go-map
```

检查器要求已登记的验收项和证据行一一对应，确认项目与版本匹配，L2/L3 核对 OpenSpec 目录与任务。发生 go.mod 或治理契约改动时保守要求 L3。Go 额外复核图谱漂移、入口、语义覆盖与 Git 跟踪。声明的批准依据不具备签名认证能力。PR 仍须由 GitHub 保护规则强制非作者复核并限制直接推送。只读审计不应用修复。

## 分期启用

当前主干的 PR 任务先运行基线策略。先单独交付路径选择器，确认主干全量检查与证据成功，再提交新版工具和技能。两个可信版本可用后配置完整 SHA 变量 NORAFLOW_POLICY_SHA 和 INVAR_GRAPH_SHA。私有跨仓读取仅使用受限只读授权 NORAFLOW_REPO_SSH_KEY 和 INVAR_REPO_SSH_KEY。不得把凭据放进回执或仓库。最终再启用 `.github/workflows/noraflow.yml` 和匹配当前树的交付记录。没有可信版本时新任务应明确失败。对外部贡献者和不受信任的分支，应先完成工作流保护与密钥隔离审核。

工作流 `NoraFlow evidence` 作为附加必需检查，与原有 CI 并行，不能替代领域测试、分支保护或发布审批。主干失败暂停发布，只走受审修复或回退。回滚使用上一个已经验证的工具版本，重新取证，不移除必需检查。

## L2 的委托记录

保持 schema 1 和既有人工路径。普通 L2 可将本版用户的明确技术委托保存在 acceptance.delegation，原样复制 workflow.py 返回的 technical_decision 到变更元数据和交付记录。spec_approved 保持 false，design_approval 保持为空。任何一侧缺记录、设计文件变化、严格校验失败或实际影响升级均不能沿用该决定。任务勾选状态不改变设计摘要，但交付时仍要求全部勾选并复核候选版本。

先验证并部署兼容的可信校验版本，再由维护方更新 NORAFLOW_POLICY_SHA。旧策略不接受委托记录，继续走人工审批并重新取证。禁止将委托转写为人工批准。这些字段供审核追溯，不能独立证明操作者身份。

## 工程证据协议 1

新模板的 workflow.quality_version 为 1。交付记录携带同一 workflow.playbook、quality_version 和当前 revision 的原始 review。无发现时 findings 为 []。未核实、严重或主要发现会阻断交付。故障修复和事故变更另需 diagnosis 及原场景复验，性能变更需 diagnosis 和可比 benchmark。详见[证据字段](../skills/noraflow/references/engineering.md)。把证据存进回执，避免把含自身摘要的报告写回元数据。旧变更不要求追补字段。先升级可信检查方再在远端依赖新规则，未更新的固定策略只检查其已支持的字段。
