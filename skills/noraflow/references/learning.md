# 持续改进协议

当前会话负责取证。用本技能的 `python3 -B workflow.py`，标准输入为单个 JSON 对象。非敏感短请求可用绝对路径和 `--json`。四个 playbook 都返回 next=read，结论在 learning 中。省略 learning 先得到指南；请求只是解释时不做实验。不要把原始会话、个人路径、密钥或外部消息直接放进样本。

## 实验

1. `{"playbook":"eval","learning":{"action":"freeze","plan":…}}` 返回私有 lock。保留完整 JSON 和 id。冻结后修改任一任务、标准、版本或样本数必须重新登记。摘要用于发现漂移，不能认证身份。执行前在授权位置留存时间与原始依据。
2. plan 包含 hypothesis、mode（compare 或 ablate）、engine（model 或 router）、models（精确标识列表）、repeats、min_gain 和 floor（百分制）、arms、tasks。compare 为 control、variant，ablate 为 full、domain、minimal。每组记录 revision，模型组另给实际 instructions。每个命名任务给 prompt 或路由 input、布尔 negative、非空 expect，键为点分字段，值精确匹配并区分数字与布尔。必须有目标和负对照。模型每格至少两次，消融至少三次。确定性路由只需一次。可选 rubric 用 3 到 6 条主观标准。
3. action=packets 加 lock 得到私有随机顺序清单。每个工人只看一个 payload，instructions 放入隔离指令，prompt 原样发送。不要提供标签、任务名、评分条件、历史或兄弟输出。使用匿名空目录和全新上下文，禁止访问其他组及 Git 历史，限制网络、工具和费用。目录名、分支和提示避免泄漏评测意图。未授权额外模型调用时止于方案或只分析已提供记录。仅在获准的 C 任务且宿主支持时独立委派，按原生编排的隔离与资源上限控制。不要用同一会话反复扮演独立候选。
4. 异步交付先按[终态协议](completion.md)收齐产物，不能把等待消息当补修依据。只核对当前实验的本地工具记录、实际加载的内容与产物。每条 results 含 ticket、model、revision、status=ok、output 对象、audit。audit.trace 是唯一执行证据引用，opened 表示工具日志证实读取了对应变体或实际向模型注入了精确文本，leaks 必须列出跨组、历史、暴露答案等污染。文件存在、代理自述不能证明读取。丢失记录、未读、无效输出、错版和掉线保留原分母并阻止推荐。不要读取其他项目会话。真实模型可用两个客户端的授权会话，路由脚本结果不能冒充模型。
5. 有主观标准时，先检查确定性探针，再给每个有效目标结果补充已脱敏 artifact。action=pairs 加 lock 和 results 得到匿名对照包。只给独立裁判 prompt、rubric、A、B，隐藏票号和作者，分两次独立判断，优先不同供应商。逐对保留裁判依据，无法独立复核时不填票。votes 为票号到 A、B 或 tie 的映射。换序后偏好反转计平，检查是否只偏爱长答案。
6. action=grade 传 lock、results 和可选 votes。先报告所有分配，再列有效样本结果。每个任务和模型计算各轮通过探针比例的配对差，报告中位数及极值，各格中位差等权平均。compare 需要达到 min_gain，候选总通过率达到 floor、全部负对照通过、无单项回退，有主观票时还需候选胜数更多。消融 min_gain=0，零探针回退，选择达到门槛的最短版本。任何审计缺口先补证据或另开实验。小样本仅支持所测任务。人工复读全部产物后才可建议推广。归档时保存脱敏 lock、results、结论和未决项。

受信任脚本的隔离回放见 [命令与样本](../../../docs/METRICS_AND_EVALS.md)。不能从实验 JSON 执行任意命令。

## 复盘与纠正

reflect 的 learning.findings 为数组。每项含 problem、proposal、skill（如 noraflow-debug）、source、scope、durable、behavior_change、used、missed_trigger、covered、enforceable。后四项及 durable 是布尔。人工核实引用文件的语义覆盖；程序仅检查入口的原文重复。输出 accepted、rejected、backlog，仍需复核触发和行动项。综合复盘或验收完成可在原任务输入顶层加 feedback，子键 reflect 和 correct 分别使用相同数据。默认不保存跨任务历史。

correct 的 learning.events 沿用[事件记录](evidence.md)。按 domain、rule、condition、gap 分组。每项含原始 event、evidence，可有 severe、missed。第一次先建回归，第二次独立复发或首次严重、漏检进入治理。用返回的 rules[].id 关联后续 learning.fixes。修复记录包含已有事件门禁的 authorized、owner、repo、measure、negative、positive、replay（每个独立事件到实测依据的映射），另填 level（architecture、types、check、test、workflow）、higher（所有更高层级到不可行原因）、enforcement、command、signal、observed、restored。信号一致、旧错复现和修复后通过才可关闭。严重项另有 review 和 residual_risk，漏检项填 miss_cause，流程措施解释 automation_limits。输出表可在获准后放入已有项目记录。不能用“已关闭”倒推写入或外发许可。

## 指令清点

运行 `python3 -B workflow.py --repo /absolute/project --json '{"playbook":"no-prose","learning":{"paths":["AGENTS.md"]}}'`。省略 paths 扫描常见入口，指定时只允许仓内相对路径。排除代码块、前置元信息和标题。以 claims 键补充 labels，每条含 class（protected、restatement、enforceable、judgment）。机械替代另给 enforcement、command、negative、positive 和 verified。程序会保守标出保护项，人工补齐特殊术语。复扫传 before=上次 files。

可传 learning.ablation，给 revision=清点摘要、domain 和 minimal 两个要省略的判断类 ID 数组。前者必须是后者的真子集。第一次附 plan，得到 ablation 锁；复算时使用相同范围、labels 和删减集合，加 lock 和 results。只允许在脱敏文档上生成样本。每项 proposed_removals 是供人复核的候选，不执行删除。应用变更后重新验收；出现回退时保留原规则和失败样本。
