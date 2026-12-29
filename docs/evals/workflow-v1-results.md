# noraflow × Invar 研发流程增强计划 v1.0 · 本地验收记录

本次按已确认的 v1.0 计划实施六个阶段。两仓均为 L2，本地修改保留在功能分支的工作树。起始主分支干净，基线等于各自本地 origin/main。未推送、发布、归档、写飞书、修改 CI、全局配置、个人知识目录、其他仓库或其他任务进程。所有用户选择和审批样例均为隔离演练。

## 1. 修改与责任

| 仓与基线 | 本地分支 | 变更与证据 |
| --- | --- | --- |
| noraflow · 7b8a246656a99c6906ac7803c0bdf91035946691 | feat/acceptance-workflow | [规格与任务](openspec/changes/align-acceptance-workflow/tasks.md)、[只读判定](../../skills/noraflow/gate.py)、[术语与体验](../../skills/noraflow/references/dialogue.md)、[PRD](../../templates/prd.md.tmpl)、[调研](../../skills/noraflow/references/research.md)、[证据](../../skills/noraflow/references/evidence.md) |
| Invar · fd230c9cb3f2ccb8b448e4097125a853c26635a6 | feat/cross-language-knowledge | openspec/changes/add-knowledge-assets、compiler 的资产解析、card 的索引与读取、engine 的检查能力、pack 与命令行的离线限制、前端示例和用户指南 |

- A 负责 noraflow 的 route、proof、incidents、candidate、交接元数据和回归。B 负责八个 Skill、交互样例、引用、文档和模板。C 负责 Invar 知识契约、前端试点、检查能力和 Go 兼容。
- 主 Agent 协调协议和验证队列，维护两份 OpenSpec，开发跳跃生成器、离线页面与联合回放，验证原始输出并复测。D 未参与开发，独立检查两仓差异和新增文件，原作者逐项修复后由 D 复审。
- 沿用现有 CI 的文件分类。noraflow 的规格位于 docs/evals/openspec，新增用例随原 intake 套件加载。跨仓只通过标识、版本、环境与证据交接，联合冒烟测试需要明确传入二进制。不新增项目直接依赖。
- 候选清单摘要在提交前于仓库根目录执行下列命令取得。提交后复核时，在对应提交的干净工作树中将第一段命令换为 `git diff --name-only --no-renames HEAD^ HEAD`。noraflow 排除报告自身，Invar 包含完整本轮正式差异。这一摘要用于复核本地版本，不授予交付许可。

```bash
git ls-files -mo --exclude-standard | grep -v '^docs/evals/workflow-v1-results.md$' | sort | xargs sha256sum | sha256sum
```

| 仓库 | 清单摘要 |
| --- | --- |
| noraflow | `36d85b74f8724ede5af6200fb356fbabb14bc5a4a7efd1908e5454a982973454` |
| Invar | `9a394a281d8a3f2d93db6e1755fa2692756bce55129c5d5e93e3d1d709a4967c` |

## 2. 对照 03-acceptance.md

各行使用上表对应候选，操作和复测命令见第 4 节。PASS 只涵盖该行可观察的本地行为。对话质量由样例审阅，机器判断使用实际运行结果。表中测试名可在两个仓库搜索。

| ID | 输入、预期与实测 | 负例、恢复和证据 | 结论 |
| --- | --- | --- | --- |
| NF-01 | “跳跃顺一点”先区分操作时机、轨迹和动画，解释中英文术语与副作用，只问一个取舍 | [逐轮对话](../../skills/noraflow/references/dialogue.md)审阅，test_interaction 核对默认单问与主动要求批量 | PASS |
| NF-02 | 追问土狼时间只解释该点，保留已答、拒绝、当前待决问题 | test_published_example_and_history、test_follow_up_and_demo。空答案和空问题列表不能清空历史 | PASS |
| NF-03 | 已授权 D1 在私有临时目录生成独立 HTML，可调参、比较、慢放、重播、复位 | test_demo_isolation 拒绝只读、预算不符、真实资源、仓内路径、软链和缺失目录。恢复安全环境后只多出私有目录和页面 | PASS |
| NF-04 | 体验和“看懂了”不确认参数。只写 PRD、只给计划和实施各有停点 | test_selection_is_independent、test_demo_respects_recorded_limit、test_all_routes_stop_at_first_gap。变更参数或选中拒绝项不能直接实施 | PASS |
| NF-05 | 按项目、变更、版本、范围和编号核对确认依据，保存或引用匹配 PRD 后才进入 T0.5，再设计 | test_jump_from_question_to_evidence、test_revision_and_research。缺确认停在 align，缺引用停在 prd，缺研究停在 research | PASS |
| NF-06 | 新承诺重新确认，拒绝边角修正保留原目标。纯实现决定可沿用未变的验收 | test_scope_approval_cannot_renew_design、test_criteria_conflict_on_same_version。只签范围仍须设计审批，终态无法恢复实施 | PASS |
| NF-07 | R0 本地证据足够可继续。R1～R3 递增要求。仅链接、缺历史、目标版本不匹配或关键未知均不能进入设计 | test_production_research、test_backend_research_merge、test_multi_agent_revision_conflict。补足同版证据和分歧处置后恢复 | PASS |
| NF-08 | 八入口共用只读判断，含调试、历史恢复、评审转修复。精确无影响的机械改动可简化 | test_all_entry_points、test_impact_cannot_downgrade_risk_or_skip_scope。声明权限影响的 L1/L2 即使有旧许可仍被阻断 | PASS |
| IV-01 | common/release-motion 关联通用 Reference 与浏览器 JavaScript Demo。CLI 与 MCP 发现、读取同一示例 | TestKnowledgeDiscovery、TestKnowledgeCatalogConflict 和联测。孤儿、错版、重名与大小写冲突可定位。移除冲突恢复 | PASS |
| IV-02 | 知识仍可读。必需驱动、分析器或架构规则缺失返回 INCOMPLETE，建议级缺失显示未运行 | TestKnowledgeRequiredAnalyzer。javascript.motion、manifest.missing、arch.missing 等拒绝，支持的 manifest 检查恢复。外部构图不能冒充语义分析 | PASS |
| IV-03 | 旧格式、三级来源、既有 Go 检索和生成仍可用。go/cmd-app 合成验证通过，实际双适配器测试通过 | TestThreeTierCatalogProgressivePlaybooksAndLint、TestBuiltinPacksGeneratorGateIsomorphism、test_second_adapter。外部模块范式单列未运行范围 | PASS |
| IV-04 | 收藏只能形成候选，Reviewed 需复核与许可，Validated 需版本和正文一致的实测，Reusable 需回归，Deprecated 要说明替代 | TestKnowledgeMaturityAndReference 拒绝无证升格、错版、改正文、失败证据和失效引用。联合查询未创建个人目录 | PASS |
| E2E-01 | 原话、选择、PRD v1.0、J-1、调研、独立设计批准、实现断言与结果串联 | [场景回放](workflow_replay.py)将包含等号改成严格小于，缺 100 ms 命中，恢复后通过。缺行、错版、原型来源、未确认手感均不交付 | PASS |
| E2E-02 | 正向建议归属业务、流程或 Invar。重跑只算一次，第二个独立故障触发治理 | [证据回归](../../tests/test_proof.py)覆盖别名、同根因、首次严重、漏检、缺失历史证据和未授权。缺防复发实测不能关闭 | PASS |
| E2E-03 | 单人逐项查和多人合流使用相同证据要求 | test_multi_agent_revision_conflict、test_backend_research_merge。未解决冲突阻断，精确覆盖冲突修订才恢复，增加新版本后重新核对 | PASS |

## 3. 四个完整回放

### 游戏 · 术语与时机

对话审阅顺序为“跳跃顺一点”→“是按了没跳、空中轨迹，还是动画衔接？”→“只调操作”→“土狼时间是什么？”→解释离台后晚按也可起跳，举出晚 80 ms 与晚 160 ms 的差异，保留当前待决问题。用户另行授权体验，再明确选晚按 100 ms、拒绝早按，最后确认验收。反向顺序也覆盖先拒绝再追问。延长窗口可能造成空中起跳感，早按缓冲则可能产生意外连跳。

[页面](../../skills/noraflow/jump.html)和[生成与模型测试](demo_replay.py)比较同样输入。Chromium 实际切换两种机制并点击五个预设，在 0 和 80 ms 成功，160 ms 失败，晚按 100 / 101 ms 与早按 120 / 121 ms 各为成功 / 失败。零窗口仅接受恰好按下。调早按窗口至 180 ms 后 160 ms 恢复成功。慢放切回原速、重播、复位有效。早按成功落地保持地面高度 78。主动起跳后不得额外借用宽限，一次缓冲只消费一次。参数为试验值。

### 前端 · 真实知识消费

“拖动更有阻力感”先澄清发生阶段，选择仅松手后减速、不要回弹。使用当前 CLI 的 convention overview、common/release-motion 及其两个 playbook 查询，并用本地 stdio MCP 实读 release-demo。核对 release-model@v1、release-demo@v1、语言、证据和不支持项。查询不执行内容。仅在独立测试中运行已审查的自有页面。

在 Chromium 断网环境，临时副本将时长调到 800 ms。拖动 128 px 后两条轨道均为 38.1465%。释放中采样为 58.625% 和 49.4115%，再次按住体验轨道停在 62.7293%，等待超过整段时长没有旧动画覆盖。重播到 100%，拖动模式的对照为一半位移，复位回到 15%。Node 模型按 120、360、800 ms 分别检查双向递减、终点和中断。设备刷新率及主观手感未经用户验收。

### 后端 · 生产调研停点

“接口稳定一点”先核对已有调用链与重试约束。逐轮问负载窗口、P95、重复请求语义、超时、降级与观测信号，未代填阈值。场景仅对已确认的“同一请求只记账一次”继续。R0 有账本反例和测试时可交计划。上游缺修复历史时停在调研，离线证据不足或重试冲突未解决时阻断。给出幂等前提和验证办法后恢复。上游记录为模拟数据，没有实际外搜或服务压测。test_counterexample 实际移除保护，观测到重复记账，恢复后仅一笔。

### 架构 · 实际生成与检查

“以后方便扩展”先明确第二种存储实现 remote，与 local 共用 Ping 和身份描述约定。只增加适配器与装配入口，调用者无需改变，禁止适配器之间依赖。[可选联测](invar_replay.py)在临时模块通过 hexagonal/adapter 生成两个实现。只注册 local 时，新 remote 触发 INV-ARCH-ORPHAN。接入后通过。再注入 remote 直接依赖 local 的代码，触发 INV-ARCH-HEX。移除错误依赖后 fast 恢复，实际运行两个适配器及注册表的三个 Go 包测试，均通过。


## 4. 环境、命令与结果

本机 WSL2 Linux x86_64，Python 3.13.5，Go 1.27.1，Node.js 24.14.0，OpenSpec 2.2.0，Chromium 147.0.7727.15。使用本地已安装工具，Invar 的验证二进制由当前工作树构建。重型任务串行，独占资源锁，GOMAXPROCS=2、GOMEMLIMIT=1600MiB、Go -p 1、测试 -parallel 1。Go 用 go-test-guarded，构建、分析和浏览器用 go-tool-guarded，任务验证使用 Invar 自带守护。无套锁、系统限额调整或其他任务进程操作。

### noraflow

| 命令 | 结果 |
| --- | --- |
| `python3 -B tests/test_intake.py --trace` | PASS，18 个测试，173 轮结构化输入，逐轮检查目录差异均为空。只读处理不依赖外部凭证 |
| `python3 -B -m unittest discover -s tests -v` | PASS，38 项，含原有交付、发布、钩子与新增示例。无跳过项 |
| `python3 -B .github/ci/test_policy.py` | PASS，9 项。无效 Git SHA 的错误输出来自预期负例 |
| `python3 -B .github/ci/validate.py`，标准输入为本轮 37 条相对路径的 JSON 数组 | PASS，语法、入口元数据、钩子权限与隐私检查 |
| 在 docs/evals 运行 `openspec validate align-acceptance-workflow --strict --no-interactive` | PASS。现有 CI 对根目录新路径和任意新测试套件有限制，故沿用现有分类 |
| `go-tool-guarded python3 -B docs/evals/invar_replay.py "$INVAR_BIN"` | PASS，CLI 与 MCP 检索、双适配器及负例两组。INVAR_BIN 为本轮 Invar 二进制绝对路径 |

### Invar

在 Invar 根目录令 I 指向本次构建的绝对路径，执行下列检查。T0 在写代码前用原有工具读图，T1 在写入前分批检查，随后以新工具复核全部正式文件。新增能力的测试均用工作树产物。

| 命令或步骤 | 结果 |
| --- | --- |
| T0 `arch graph --format json`、`convention overview`、规范卡与 production-references 规则核对、`openspec list --specs`、`openspec list` | PASS。沿用现有 compiler、checks、delivery、engine 边界，未增加包或变更架构契约 |
| T1 `"$I" -C "$PWD" guard --pre-write <相对路径>` | PASS，最终覆盖 28 个文件 |
| `openspec validate add-knowledge-assets --strict --no-interactive` | PASS。两仓均另将计划范围、独立的当前验收草案与 meta.yaml 对照送入 gate，识别为可实施，未推导发布许可 |
| `go-test-guarded -count=1 -run '^TestKnowledge' ./pkg/engine ./internal/invar/convention/card -v` | PASS，发现、成熟度与引用、目录冲突、分析能力四组及子用例 |
| `go-test-guarded -count=1 ./internal/invar/compiler ./internal/invar/convention/... ./pkg/engine ./internal/invar/pack ./internal/invar/mcpserver ./internal/invar/cmd/{packcmd,conventioncmd}` | 修复后 PASS，含内置范式和旧卡兼容。无测试文件的包不算用例通过 |
| `go-tool-guarded go build -o "$I" ./cmd/invar`，`"$I" -C "$PWD" policy validate`、`convention lint` | PASS，合并目录 18 张卡，0 问题。此数含本机可读层，不代表全部内置 |
| T2 `go-tool-guarded "$I" -C "$PWD" check --profile edit --file <全部变更Go路径逗号分隔>` 和 `check --profile fast --scope full` | PASS，分别检查 5 和 45 个单元，零错误、零警告 |
| `go-tool-guarded go vet ./internal/invar/compiler ./internal/invar/convention/card ./internal/invar/pack ./pkg/engine ./internal/invar/cmd/packcmd`、变更 Go 文件 gofmt -l、两仓 git diff --check | PASS |
| `node conventions/common/playbooks/release-motion.test.js`、两个临时页面的离线 Chromium 操作 | PASS，模型和浏览器实测见第 3 节。未使用真实项目数据 |
| `pack test go/cmd-app`、`pack test service/gin-resource` 及 JSON 输出 | PASS，前者生成 5 个文件。后者离线合成检查 9 个文件，文本及 JSON 都列出 NOT RUN 的 Go 分析、构建、测试、完成阶段检查 |
| T3 `nice -n 12 "$I" -C "$PWD" verify --profile task --base origin/main -o json` | PASS，102877 ms，45 单元、20 规则、0 错误、0 警告，6 个验证器通过 |

T3 通过项为受影响构建、受影响测试、MCP 与 IDE、Go 语义分析、Blueprint 和规范卡专项。受影响测试的输出中 12 个包有通过结果，25 个包标注无测试文件。Go 语义分析、Blueprint、规范卡专项执行了竞态测试。未将其扩大为全仓竞态结论。

- 工作树快照为 `sha256:2ae274353bbb154c3755c1f76e6491fa011c742a949a7cd91eb115467c6f42cb`。
- T3 证据摘要为 `sha256:6ffdd2ef723095b4b3596c98073ac9538d3a10dc0a4db33d419243f4422ca160`。
- 本机原始结果保留在 noraflow 的 .tmp/workflow-v1 与 Invar 的 _output/workflow-v1，含 trace.jsonl、tests.log、policy.log、knowledge.log、review-red.log、review-fixed.log、browser.log、replay.log、task-first.json、task.json。两处都是本地忽略目录，部署和测试不读取这些记录。为保持候选快照稳定，未将验证摘要回填到被验证的 Invar 元数据。两仓都停在本地交付前，未归档。

## 5. 红测、独立评审及修复

| 来源 | 原始失败或缺口 | 修复与复验 |
| --- | --- | --- |
| 首轮红测 | 旧 route 在完整旧授权下忽略当前限制、缺失 PRD 与调研冲突。缺少原型路由和正向候选入口 | 分离只读判定与受限生成。引入版本、身份、选择与研究覆盖检查。旧判定原样回放后按缺口停止 |
| 首轮红测 | Invar 旧目录缺少试点，旧格式不识别 asset。缺 JavaScript 驱动和错误 manifest 分析器原先均误报 PASS | 新增可选登记及证据约束，必需检查缺失返回 INCOMPLETE。错版、缺证和失败状态均有明确断言 |
| 兼容回归 | 初次扩大回归，9 个需要外部模块的范式在本来只运行清单检查的隔离环境触发缺 Go 驱动 | 在临时副本限定本次可运行的检查，原范式保持不变。NOT RUN 传播至 CLI 文本、JSON 和变体，回归通过 |
| 独立评审 D · 授权与恢复 | 旧授权上限无法限制演示，终态仍可实施，空列表丢失历史待决或已答内容，无效上限可进入机械简化 | 明确当前限制和审批上限，关闭任务停止恢复，按序合并已答与待决。D 最后另做六组只读复核 |
| D · 版本与风险 | 同版不同指标、权限降级、新范围复活旧设计、无关调研处置覆盖后续修订 | 比较显式 criteria，声明高风险影响必须 L3，单独绑定范围审批身份，精确匹配 resolved_revisions。旧方案不随范围续期 |
| D · 结果与复发 | 新版证据删顶层版本可绕过核对，残缺的早期严重或漏检记录被忽略 | 拒绝混用版本，缺失同根因记录返回待归因。版本化证据要求生产来源和当前版本，旧无版本格式继续可读 |
| D · 原型 | 早按成功后角色穿过地面，900 ms 时纵坐标 195，预期 78 | 限制有地面的落点，保留离台失败下落。Node 与浏览器复验均落在 78 |
| D · 知识与检查 | 同层同名或大小写冲突会选错资产，未知 arch.* 检查被跳过，缺建议检查无说明 | 目录诊断指出双方来源。仅跳过已由专用检查执行的三个规则。缺必需检查阻断，适用的建议级检查显式告警。CLI 负例和恢复退出码从 0/0/0/0/0 修正为 2/0/2/2/0 |
| D · 可移植性 | 自动 CRLF 换行可能改变自有 HTML 的摘要，旧指南夸大离线覆盖 | 仅该 HTML 用仓内属性固定 LF，git check-attr 验证。更正覆盖范围与全局写入授权说明，未在 Windows 实机检出 |

D 未参与实施。复审先确认首轮触发条件全部闭合，另指出空答案列表覆盖历史。A 修复后 D 独立复验通过，未遗留已报告阻断项。

### 失败重试与环境差异

- 既有 Lean 工具链测试会优先读到本机 lean，导致替换测试桩 lake 后摘要不变。首轮 pkg/engine 为 FAIL。仅在该次测试环境从 PATH 排除 .elan/bin 后，同一用例和包通过。未改 Lean 配置、工具或原测试断言。
- 第一次 T3 为 FAIL。禁止模块查找时，Kratos 临时项目无法按包名解析本机已缓存的 github.com/kr/text，后续验证耗尽共享 180 秒。确认本次子进程已退出、压力恢复正常，先用本机文件代理重试同一 Kratos 测试，通过后再完整重跑。未改超时、项目依赖或全局 Go 配置。
- 本机复测环境如下，在 Invar 根目录独立子 Shell 内设置。文件代理路径以本机现有 GOPATH 模块缓存为准。GORACE 只省去竞态进程退出后的等待。执行 T3 时不额外套锁。

```bash
export PATH="$(printf '%s' "$PATH" | tr ':' '\n' | grep -v '/.elan/bin' | paste -sd:)"
export GOPATH="${PWD%%/src/*}"
export GOPROXY="file://$GOPATH/pkg/mod/cache/download"
export GOMAXPROCS=2 GOMEMLIMIT=1600MiB GOFLAGS=-p=1 GORACE=atexit_sleep_ms=0
export GO_TEST_GUARD_MODE=exclusive GO_TEST_P=1 GO_TEST_PARALLEL=1
I="$PWD/_output/workflow-v1/invar"
mkdir -p "$(dirname "$I")"
go-tool-guarded go build -o "$I" ./cmd/invar
nice -n 12 "$I" -C "$PWD" verify --profile task --base origin/main -o json
```

## 6. 剩余边界、建议与回退

| 状态 | 范围和处理 |
| --- | --- |
| NOT RUN | 用户主观手感、移动设备、其他浏览器和真实产品项目。由产品负责人按同设备、同输入、当前 PRD 另做体验确认。测试中的模拟决定不构成授权 |
| NOT RUN | 全仓竞态、完整 CI profile、远端平台和真实凭证联调。此次 L2 只执行适用的本地门禁。需交付时按目标项目的审批和资源窗口安排 |
| N/A | 新语言调度器、通用 JS/TS/React/Vue 分析器、外部写入和发布均超出本轮范围。若业务要求其中的检查，当前必须列为未支持并阻止验证通过 |

判定器校验字段和一致性，无法独立认证人、推断未申报影响，或证明引用的自然语言与源码事实正确。跨会话应保留原始依据。后续可先把工具链测试桩彻底隔离，再按真实项目选择下一个技术栈。新适配需要明确语言与运行环境、稳定接口、受支持的检查、正反例、兼容和回退方案。

若流程误放行，先停用受影响写入入口并恢复原判定路径，保留已确认记录和新增反例。知识兼容出现问题时，先隔离新增资产，再恢复既有卡片读取与检索，用同一 Go 生成和双适配器样例复测。仅回退本次差异，保留无关工作。
