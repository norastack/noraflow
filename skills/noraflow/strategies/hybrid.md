# 混合执行

主会话负责调研、设计、实施、局部验证、集成和交付。只在当前用户要求混合，或 C 判定 hybrid 后，给一个全新只读工作者做独立检查。不要传实施者的判断或整段历史。

1. `--hybrid --host codex` 或 `--hybrid --host claude`。已有变更加 --repo。项目、变更和当前修订必须明确，传 review_scope 描述预期、工件路径和风险。不要把模型自述当修订号。
2. 在 review 或 verify 收到 dispatch 后，只使用 team.orders[0]。工作者与作者必须不同，team.author 可记录作者句柄。只允许检查指定候选与相关需求，禁止写入和再委派。先保存实际 running，再接收 reported，要求 evidence、findings（可为空）和 changed=[]。只有核对过结果才填 parent_check。
3. 读[独立评审](interrogate.md)，用 reviewer/发现编号填写 team.checks。缺少复核时停在 review-evidence。只审查时报告结论即止，获准实施时对阻断问题回原流程处理。修复改变修订后另开轮次。
4. 带着相同的 team 事实或保存点复判，直到当前修订通过原证据门禁。只有一名有效复核者，失败可在确认停止后按预算替换一次。不能用缺席、通知、费用耗尽或过期意见替代审核。review-unavailable 说明还缺独立复核。

仅做只读评审时的最小输入示例：

```json
{"playbook":"review","project":"ledger","change_id":"limit","revision":"fixture-v1","review_scope":"只读检查 limit.py 的闭区间上界"}
```
