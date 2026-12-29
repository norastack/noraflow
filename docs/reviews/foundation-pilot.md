# Nora 局部试点评审 · 首轮本地记录

**建议进入 Nora 的隔离试点，首步限 AIWorkload 的旧行为记录与只读存储比对。** 手工参考与生成项目的运行结果一致。产品真实存储键、权限和恢复路径仍需核实，暂缓替换写入入口。试点实施另行评审。

## 本地技术联调通过 · 仅限 I4 r1

S3 在 `invar/_output/s3/matrix.md` 给出技术结论，S4 在 `plans/04-noraflow.md` 的 F3 逐项链接原始证据。路径从四仓共同目录计算。下列结论仅取自实测。

| 对象 | 实测组合与边界 | 原报告 |
| --- | --- | --- |
| A1、A2 | `github.com/LiangNing7/goutils v1.3.0` 和 G3 r1 `1772f7476b080ce9ffbaae2d43e47580ba925149` 生产代码相同。S1 Go 1.24.0、S3 Go 1.27.1。服务启停、配置、错误和单次命令通过 | `goutils/docs/verification.md`、I4 的 A 行 |
| B1、B2 | `github.com/norastack/controlplane` C4 r1.1 `4da26374cb77337ae3e613df23f42c7eeb8fb7c1`。Go 1.27.1，Kubernetes v0.37.0，controller-runtime v0.25.1，etcd 客户端 v3.7.1、服务端 3.6.11。r1.1 重建与生成运行通过。重启保留对象，冲突可重试，稳定无多写，删除后连续 10 次 404 | `controlplane/docs/verification.md`、I4 的 B 行 |
| B3 | S2 修正独立入口的 kubeconfig 重复注册后，单独构建、配置、依赖通过。外部集群运行未测 | `controlplane/docs/evidence/manageronly.log` |
| N1、N2 | Invar 候选源码 `03757f625f1389c953a0cca4fa2774c71e7da621`。两处漏注册分别由静态检查和实际启动发现，恢复后复测通过，验证预览不写、重复生成、缺标记与多入口保护 | I4 的 N 行 |

## 流程与回退

[R1 通过，限配置恢复和同版复现](r1.md)。S4 从副本移除候选恢复行，评审定位到 S1 G4。补回原行后复核通过。A 仅用临时配置。B 同版重启能读回原 UID 与资源版本。首版无降级对象，旧程序读取新写入数据和备份恢复尚未验证。

## 试点范围与退出条件

以 `LiangNing7/nora` 的 `3a07335cdbb84088db1addd30ce9c9076b293df0` 为评审对象。仅核对 `ai.nora.io/v1alpha1` 的 aiworkloads、status 与对应控制器。详见 `controlplane/docs/pilot.md`。

1. A 间接依赖 Kubernetes v0.33.1，B 未引入 goutils。S1、S2 需核实产品同时选用两者时的依赖与行为。产品维护者用隔离副本录制旧客户端的发现、列表与 watch、校验、权限、状态和删除行为。S2 核对真实前缀、键、编码和加密，先只读验证旧数据。产品维护者另在隔离副本演练备份恢复和旧程序读回，核对恢复点之后的增量写入。
2. 单独评审存储、API、控制器三步。保留原 REST provider、自定义匹配与索引、打印、状态策略、授权与准入。S2 补适配，S3 对受影响入口复测。
3. 旧对象不可读、权限变化、持续写入或删除后重建时立即停新写入者。只有验证旧入口可读或隔离恢复成功后才切回，禁止两个控制器同时写入。

**正式发行尚未评审。** B 依赖本地 go.work。受主机资源限制，S3 的全量范式、task、CI 和 race 暂缓，交付前需补测。发行前需验证可获取模块、脱离工作区的构建、支持矩阵和恢复方案。未覆盖组织新导入路径、KAI 旧版本线及产品整仓迁移。
