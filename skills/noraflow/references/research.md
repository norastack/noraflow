# T0.5 · 生产级技术调研

入口为[已确认且已保存或引用的同版 PRD](acceptance.md)。只写 PRD 到此已结束。需求理解期的只读核实只用于解释和判断可行性。正式调研完成后再做技术选型、设计、计划和工程生成。

## 从本地开始

在启用 Invar 的 Go 项目里按 [Code Map](code-map.md) 先查已有接口和同类实现，双向核对调用、函数值引用及实现候选。按验收编号记录查询词、修订、命中位置、适用性与复用决定。工具不可用时回到源码检索，不能把查询失败当作没有实现。

涉及 Go 服务、库或控制器时，按 [Go 开发与评审指南](go-development.md)选择受影响的接口、依赖、日志和生命周期。把现状、反例与待验证项记在相应验收 ID 下，交给设计和评审复用。

按验收 ID 写出行为、失败后果与实际运行环境。先查项目当前实现、调用链、失败测试、组织公共库、已选依赖版本和 Invar 范式。核实限制与适用条件。只有正常路径，缺少关键错误、恢复或兼容语义时仍有缺口。已有充分依据的项目不外搜。

可用时展开 `invar_convention(workdir="<绝对路径>",topic="common/git-and-refactoring",playbook="production-references")` 或 `invar -C <绝对路径> convention common/git-and-refactoring -p production-references`。查询通用知识时一并记录验收 ID、PRD 版本、领域、语言、框架与运行环境。用 `invar -C <绝对路径> convention overview` 发现概念，例如前端松手减速可读以下条目。

```bash
invar -C "$PWD" convention common/release-motion -o json
invar -C "$PWD" convention common/release-motion --playbook release-model
invar -C "$PWD" convention common/release-motion --playbook release-demo
```

核对资产标识与出处、引用版本、成熟度、适用范围、证据和局限。分别报告能否讲解、检索、生成、静态检查和运行验证。读取时不执行内容。Demo 体验仍走[隔离授权](dialogue.md)，模型验证不能证明浏览器手感或生产行为。无 Invar、版本不符、卡片被替换或无适配器时继续讲解与调研，列明缺口。缺少必需检查仍阻断验证。

## 按缺口取证

只针对缺口用公开技术词查 GitHub 官方实现或生产上游。核对消费方实际版本、入口源码、测试、修复历史和许可。只读外部资料，不发送私有实现、内部地址、数据或凭据，不执行来源脚本，不默认复制源码或增加依赖。区分已证实、推断和未知。

下表是 `research[]` 记录模板。每条写 `project`、`change_id`、需求 `version`、适用的 `ids`、`kind`、`depth` 和实现 `revision`（固定版本或提交）。同一 ID 若有多个缺口，逐项取证。所有编号都需覆盖，不能靠补一条正常路径抵消失败场景的缺口。

| 深度 | 适用场景 | 所需证据 |
| --- | --- | --- |
| R0 | 成熟本地实现，`kind=local` | `evidence` 路径和调用点、`tests` 相关测试、`limits` 适用条件 |
| R1 | 常规缺口，`kind=upstream` | 下表的完整上游记录 |
| R2 | 新模块或复杂交互 | R1 加 `comparison`，对比独立方案、维护情况、故障历史与边界测试 |
| R3 | 高风险核心能力 | R2 加 `failure_model`、`compatibility`、`isolation`、`rollback`，附隔离结果和回退判据 |

| 上游字段 | 内容 |
| --- | --- |
| `source`、`entry` | 可复查来源（稳定项目名，不含修订）、本地缺口、入口文件与函数 |
| `architecture`、`dependencies`、`license` | 架构与运行假设、依赖、许可及采用限制 |
| `tests`、`history` | 对应测试、Issue、历史修复与受影响版本 |
| `choice`、`limits` | 比较复用、封装、借鉴和独立实现，说明取舍、前提、维护成本和局限 |
| `counterexample`、`verification` | 并发、超时、重复、过载、部分失败、重启或资源清理的本地反例与验证方法 |

离线、禁止联网或无法核实时用 `kind=offline`，记录 R0 字段、`reason` 及 `sufficient`。仅在固定版本的本地依据足以支持承诺时填 true。R1～R3 还要提供对应深度的完整证据，禁止为离线降低标准。按记录列出 `critical_unknowns` 和 `conflicts` 字符串列表。未解决关键未知或冲突时停止推进相关设计。

## 合流与交接

合流时按[调研成果归属](routing.md)输出可复用成果清单，逐项执行 `gate.py candidate`。分开记录运行时代码、提供方接入方式、通用知识、自动检查、业务决定和流程改进。每项引用对应的调研证据和验收 ID。没有候选时说明原因。只交付调研或计划时清单留在答复中，进入开发时将引用交给验收复盘。

默认单 Agent 依次完成项目发现、源码分析、历史问题与测试、适配与维护成本评估。已获多 Agent 授权时可按这四项分工，使用相同模板。主 Agent 逐条复核来源、版本、运行前提和反例。消费方有固定要求时传 `target_revision`，须与 `revision` 匹配。相同来源与验收 ID 出现不同修订时，在同一条记录中填写 `conflicts`、处置依据 `resolution` 和字符串列表 `resolved_revisions`。列表必须与本次冲突的修订集合完全匹配。新增修订后重新复核，不能沿用旧结论。单人路径也保留分歧及取舍，不以票数或推荐代替验证。

若结论改变承诺，回到讲解、完整新版确认、PRD 更新和受影响证据复核。只改变实现时记录设计取舍。引用一次研究记录，把已确认行为交给 Delta specs，选型与限制交给 design，失败断言、验证命令和回退条件交给 tasks。只要计划时交付即停。获准实施后先观察预期失败，再修复复跑，按[证据与复盘](evidence.md)验收。
