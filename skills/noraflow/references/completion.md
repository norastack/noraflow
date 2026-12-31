# 工作结束、结果保全与恢复

收到 running 后保留实际句柄；progress、notification 都是非终态，继续等待。只有工作者确实完成、有同版 evidence 和结构化结果才能登记 reported。先保存报告再复核。recheck-worker 时给对应事件补 parent_check 后重判。reconcile-team 时先确认真实状态，不能把等待当成验收失败。不得仅凭控制器首条 result、工具启动成功或子任务通知触发补修。失败和超时单独记录原因。

## 结构化交付

控制器从一次宿主调用的完整事件流取结果。使用 `python3 -B completion.py --host claude --require gpu key` 读取标准输入 JSONL，或传 --host codex。字段按实际交付约定声明。持续消费到流关闭，不能在第一条 result 停止。原生会话没有这种流时按原生工具状态核对所有句柄，仍执行相同规则。普通文本回复不适用这个 JSON 提取器。

- wait-workers 表示仍在运行，await-final 表示缺少最终结构化输出，两者返回码 2。等待原会话或报告缺口，不另发补修。not-delivered 返回码 1，保留已用额度与成果。调用进程异常退出也按未交付处理。
- ready-for-verification 返回码 0，仅允许进入实际验收。允许纯 JSON 或末尾唯一的 JSON 代码块。多块或缺字段不能提交。默认读取 Claude Code 的主会话流、单轮已授权记录或 Codex 的原生事件。只使用本轮数据。禁止以解析成功代替测试。
- 允许临时落盘时，传 --save-dir 和全新私有绝对目录，在收到原生回执或通知时立即保存可用的工作者内容。仅摘要不算完整产物。需要精确代码时优先保留隔离副本或下方 artifact。保存的文本均为未受信数据。

若 Claude Code 在子任务结束后、写入回执前中断，可在获准的临时目录配合 --save-dir 和 --claude-session 使用当前会话 ID。只恢复同一会话、匹配未完成 toolUseId 且宿主标为 finished 的工作者最终文本。不能把恢复的文本视为父任务已交付。先独立执行相同验收，再按预算决定是否复用。

P4 的 eval 请求可在 learning 中传 action=collect、host、fields 和单次调用的脱敏 events，检查 learning.next。完整本地流优先经 completion.py 直接处理，不要将原始日志装入模型上下文。只有 ready-for-verification 才能给判定器评分；未结束时继续收取，最终仍无交付记 dropout，不能当成“SQL 有误”自动补修。

## 同版保存点

允许保存本地中间产物时，主会话在派单前选不含敏感信息的唯一短键，并在每次 workflow.py 判定带 `--checkpoint <键>`。不获写授权时只在当前会话保留。默认路径为 ~/.local/state/noraflow/rounds，遵循 XDG_STATE_HOME。目录 0700，文件 0600。不要保存会话正文、密钥、无关代码或外部授权。整理完毕后按授权清理本轮文件。无需保存时原来的无状态输入仍然可用。

- 每次接收结果立即登记，不等其他工作者。可在 reported 附 artifact（JSON 或代码字符串）和短 reference。每次用 team.append 追加新事件，或提交完整 team.events。两者互斥。主会话重新核对后可以给已有的 reported 补充 parent_check，不能改旧报告。预算不足或中断时已写入的产物仍在。
- 重启后核对原始授权、宿主、阶段和当前候选。带同一键、订单、预算配置和修订，省略 events 和 append 恢复；按实际句柄确认在途工作。使用 `python3 -B checkpoint.py <键> <run> <工作者 id>` 提取产物，核对返回的 revision、摘要和原始差异后重跑验证。保存点不能授予权限。输入变更必须重新建轮，禁止把旧成果直接标成通过。
- Arena 提前结束只用于预先声明 team.race=first-verified 的客观竞争。主会话复验后传 team.winner（run、id、verification）。收到 cancel 先终止剩余工作者并登记 cancelled，全部收尾后才可选用结果。要求完整比较时仍须走交叉评审。
