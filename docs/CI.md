# 分层验证与交付

两仓各自携带运行入口，避免检出其他仓或在 PR 期间下载治理代码。共用判定器以 noraflow 的 `.github/ci/{pipeline,policy,test_policy}.py` 为源，更新后与 Invar 同名文件逐个 cmp。各仓 `project.py` 声明检查与产物。命令在仓库根目录运行。GitHub 验证需要 Linux、Python 3.11+、PyYAML、gh、Git，Invar 另需对应 Go 工具链。工作流在托管执行器准备工具。

| 阶段 | noraflow | Invar |
| --- | --- | --- |
| 提交前 | `bash templates/githooks/pre-commit` | `bash .invar/hooks/pre-commit`，有配置时在临时契约副本对 Go 路径执行 T1 |
| PR | 选中路径的脚本、配置、Skill 头和隐私检查，按归属追加流程回放或 CI 测试 | 从目标分支编译检查器，执行可信静态检查和 `verify impact`，按包合并同参数测试，保留必要竞态和专项命令 |
| main | 全部文件校验、全部回放和策略测试，按提交打包 noraflow.tar.gz | 工具就绪、go mod verify、构建、二进制安全检查、vet、契约、ci 全仓竞态和集成、慢测试、范式生成一致性、规范卡和产物冒烟 |
| 发布资格 | 按主分支 SHA 和 noraflow.tar.gz 核对 | 按主分支 SHA 和 invar 二进制核对 |

提交前读取 Git index 原始内容，不写工作树，记录秒数。需要 Python 3，YAML 与 Skill 检查需要可被 `python3 -I` 导入的 PyYAML，Go 需 gofmt，受治项目需 PATH 中的 invar。5 秒为体验目标。初始化脚本保留已有钩子，手动串联时只选一个暂存检查入口。

## 已接入 Code Map 的 Go 项目

将下面的只读检查用于交付前的候选版本和干净检出。路径指向已安装或已核实的 NoraFlow 检出。项目需自行接入 CI 作业，安装全局技能不会自动修改仓库的远端工作流。

```bash
# 在目标 Go 模块根运行
invar codemap check
invar codemap semantics check
# 交付时可直接使用这一条，包含上面两项、入口导出和 Git 跟踪检查
"$NORAFLOW_ROOT/scripts/finish-code-map.sh" --check
```

- 地图漂移时回到 Verify，检查当前修订、必要测试和 T3。若仅有业务说明待补，在已授权的当前模型会话中按[语义交接](../skills/noraflow/references/code-map.md)恢复。CI 本身不调用模型、不运行 update 或 apply、不修改 Git。
- 就绪目标按独立入口处理函数计数。0/0 表示尚无目标。记录注册条数、就绪数、总数与待办数，不能把有待办的快照当作验证成功。模型的置信度不能代替领域测试。
- 获准暂存后核对 `.invar/codemap/`、`docs/codemap/index.html`、已生成的 `semantics.json` 与项目适用配置。带源码的个人导出不自动交付。主干失败按下方恢复流程走受审修复或回退。

## PR 和合并

单个必需作业在开始 checkout 前记录时间，环境准备、差异分析、子命令、结果和上传共享 5 分钟。子命令用剩余时间，超时清理进程组。执行器硬停可能来不及上传，按缺失失败处理。排队时间见 Actions 的创建与开始时间。只有同一 PR 的更新会取消旧运行。只监听 main push 和指向 main 的 PR，主分支运行互不取消。

比较共同祖先到 PR head 以及 base 到实际合并提交，以 NUL 分隔，改名按删除加新增处理。提交父节点、当前 PR head、合并 SHA 和 base 需匹配。缺失基线、未知归属和空差异均阻断。普通文档跳过行为测试，Go 嵌入资源优先按真实归属处理。无预热，无 PR 全量兜底。公共输入可以扩大到整个模块，超时继续失败。每个命令的输入、耗时、退出状态和未运行原因见 report.json，失败日志见对应 Actions run。验收编号和正反例见 PR 证据包。

PR 的目标 SHA 提供执行器、规则和 Invar 工具。候选校验脚本无法替代目标分支选择器。GitHub 对工作流本身的保护需要另行配置，仓内 YAML 不能自行建立信任。只对审核通过的策略版本启用，首次启用分两批。先保留旧 PR 检查，合入检查器、测试及新的 main 作业。确认该 main 的真实验证报告可取回，再切换 PR 作业。若目标分支只有旧的绿色状态而没有新报告，PR 会被阻止。远端需独立保护工作流及治理文件、要求可信工作流成功、严格同步最新 main、撤销过期批准，并在合并前复核结果。禁止仅依赖同名状态。未启用这些设置时只视为本地演练。初次启用或必需结果缺失时，先取得对应 main SHA 的完整记录。

main 失败后只允许授权评审者人工核实修复范围和失败记录。非作者且有写入权限的评审者对当前 head 提交 APPROVED，正文严格为 `Recovery: Fix run=123 focused` 或 `Recovery: Revert run=123 focused`，将 123 换成失败 run ID。重新运行 PR 检查。分支名、标签和作者自批无效。等待、取消、缺失时保持暂停并复跑未完成的 main。已明确失败的同一 SHA 不因重跑成功而解除，新 main 全绿才恢复。

## 发布前只读核对

从受保护的策略工作区使用已授权的只读 gh 身份。设置 GITHUB_REPOSITORY 为 owner/repo。使用完整 SHA 和保留原文件名的待发产物。

```bash
python3 -B .github/ci/policy.py "$SHA" "$ARTIFACT"
```

普通 PR 与发布都要从可信运行取回小型 evidence 报告，按本仓 MAIN_CHECKS 核对必需项和退出码，拒绝报告自行缩减检查项。实际产物单独上传至 verified-运行号-尝试号。报告过期或取消需要复跑主分支作业。

按精确 SHA 查 ci.yml 的 main push 运行与历史尝试，从对应运行下载 evidence-运行号-尝试号。核对阶段、策略、必需项、运行号、尝试号、文件名和 SHA-256。拒绝伪造的本地旁证、过期或缺失记录。允许取回较早全绿产物。成功仅表示可交审批，未执行部署、灰度、回滚或远端配置。

## 回退

若选测漏项或误放行，先暂停相关合并与交付，保留报告及反例。用修复 PR 回到最近已验证的策略及对应必需检查，核对新 main 的全量结果。钩子可恢复到各仓启用前的版本。保留当前需求、已批准的规格与证据。切勿为了恢复而直接修改全局工具或线上环境。

## 机器校验

已接入项目按[交付检查](DELIVERY.md)把验收、审批、任务、证据和候选索引关联到同一个版本。PR 和 main 的 NoraFlow evidence 作业使用同一只读入口。基线规则、可信程序和远端授权须分阶段部署。
