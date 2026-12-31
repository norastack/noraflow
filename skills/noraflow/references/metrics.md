# 日常研发指标

指标独立于业务验收。启用后使用实际安装目录的 workflow.py 入口即可自动观察；无需手填 Token 或维护日志。每个有效用户轮次、新的验收结果及获准的返工都用当前事实重新判定。跨轮沿用同一 project、change_id 和 draft.version。未建档任务可先用稳定的短标识。不要为统计编造身份、失败、确认或测试。不要把原始对话作为指标输入。

通过 `{"playbook":"metrics","days":14}` 查看本机最近与前一个等长窗口。可另传 client（codex / claude）和 project。也可用 eval + learning.action=metrics 获取 P4 建议。只做本地查询，不自动启动模型或修改规则。回放和自动化使用 NORAFLOW_METRICS=off，单次调用可传 metrics_off=true。

主、子和任务合计读 summary.usage 中的 main、children、total。指定 project 与 change_id 或传 details=true 时还会返回 tasks 和各匿名工作者。汇报时列出三组输入、输出、缓存、总量和状态。total_tokens 只加输入和输出，缓存已含在输入内，峰值取最大。pending 是未结算，partial 是缺口，观察小计 observed_tokens 不能当成最终合计。原有 summary 平铺字段仍只表示主会话。

输入总量是每次请求输入之和，包括重复上下文和缓存命中。另列缓存读取、输出、单次输入峰值及宿主提供窗口时的峰值百分比。交互按执行过入口的主会话轮次去重，decision_stops 是进入决策状态的次数，不是用户发言条数。缺失用 null，pending_turns 表示还可能补齐用量。取证不完整时说明覆盖，不能把未采集解释为零成本。

按任务版本计算返工和本地质量，分母是已观察到明确验收结论的任务。首次通过、最终验证、确认合并与有依据的回滚分开。观察到返工请求且实际进入 debug 才开始一轮返工。验证失败返回后重新判定。没有真实回滚依据时省略 rolled_back。对照结果只提示值得复查的环节，正式采用须执行 [P4](learning.md) 的独立实验。完整口径见[指标指南](../../../docs/METRICS_AND_EVALS.md)。
