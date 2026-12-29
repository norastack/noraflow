# T0.5 · 验收确认后，设计、计划、选型和生成前

按验收编号检查本仓代码、失败测试、批准的依赖和范式。若均覆盖，记录 kind=local 与 evidence（文件、测试、适用条件），跳过外搜。只有成功路径时仍有缺口。

可用时展开 Invar 的 `invar_convention(workdir="<绝对路径>",topic="common/git-and-refactoring",playbook="production-references")` 或 `invar -C <绝对路径> convention common/git-and-refactoring -p production-references`。无 Invar、版本旧或覆盖卡片时沿用以下最低要求。Agent 用公开技术词检索 GitHub，遵守禁止联网要求。禁止发送私有代码、内部数据或凭据，禁止执行来源脚本、照搬代码或自动引入依赖。

每条研究或复用记录写明 version 和 ids，全部 ID 都要有本版依据。每个缺口记录 kind=upstream 与下列信息，连同验收编号交给设计和测试。多项缺口逐项判定，全部满足才能前进。

| 字段 | 内容 |
| --- | --- |
| source、tests | 本地缺口、官方或生产仓链接、适用版本或提交、文件、函数和相关测试，核对消费版本 |
| history | 修复记录、Issue 或版本说明，区分已验证事实、未知项与推断 |
| choice、limits | 比较复用、封装和独立实现，说明采用及舍弃、运行假设、许可、依赖、维护和扩展边界、观察与回退 |
| counterexample | 并发、超时、过载、重复、部分失败、重启或资源清理如何在隔离环境中证伪 |

离线、禁止联网或上游无法核实时使用 kind=offline，记录 reason、替代 evidence、limits 和是否足以支持承诺 sufficient。仅本地证据足够才填 true。影响承诺的未知项回到用户，实质变化需展示新版并重新确认。外部资料无法代替本地验证。
