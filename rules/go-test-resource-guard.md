---
trigger: always_on
---

# Go Test Concurrency & Host Resource Guard

1. **禁止多 Session 裸跑 `go test -race` 与全仓重型 Go 分析工具**：
   - 本地开发环境中，所有 `go test`（尤其是携带 `-race` 或全量/多包测试）必须通过 `go-test-guarded`（非登录 Shell 未包含 `~/.local/bin` 时使用 `~/.local/bin/go-test-guarded`）、仓库 `make test` / `scripts/test.sh` 或 `invar verify` 执行。
   - 重型全仓 Go 工具（如 `govulncheck ./...`、`golangci-lint run`、全仓 `go build ./...`）必须通过 `go-tool-guarded`（`~/.local/bin/go-tool-guarded`）执行，共享同一把跨 Session `flock` 锁、宿主机内存/PSI 准入门禁、Go 运行时限流（`GOMAXPROCS`/`GOGC`/`GOMEMLIMIT`）以及 `systemd-run --user --scope` cgroup v2 内存+Swap 硬顶（默认 `MemoryHigh≈50%`、`MemoryMax≈65%`、`MemorySwapMax=2G`）。
2. **禁止在含 `test/e2e` 的大仓盲跑 `go-test-guarded -race -count=1 ./...`**：
   - 存在 `scripts/test.sh`（排除 `test/e2e`、`test/integration`）的仓库，全量单测统一走 `scripts/test.sh` 或拆分为 `./cmd/...`、`./internal/...`、`./pkg/...` 分段执行，避免把重量级 E2E 测试卷入 `-race` 冷编译。
   - 跑全量 `-race` 或 `govulncheck` 前，确认未同时运行 `minikube` 等重型本地集群容器。
3. **测试阶段分层（减少无谓 `-race` 争抢）**：
   - **TDD / 调试迭代期（`noraflow-build` / `noraflow-debug`）**：默认**不加 `-race`**，只跑受影响包或定向 `-run` 单测（如 `go-test-guarded ./internal/foo/... -run TestBar`）。
   - **验收期（`noraflow-verify` / 并发敏感改动）**：再统一执行带 `-race` 的受影响包测试、仓库 `make test` / `scripts/test.sh` 或 `invar verify`。
4. **排队纪律**：
   - 当终端输出 `[go-test-guard] waiting ...`、`[go-test-guard] host busy, deferring ...` 或 `[go-tool-guard] ...` 时，说明宿主机正在运行其他 Session 的重型任务或内存/换页压力偏高，属于正常流控排队；**严禁中止后裸跑重试，也不要并发再开第二个测试/分析命令**。
   - 仅在明确确认宿主机空闲且有特殊调试诉求时，才允许显式传入 `GO_TEST_GUARD=off` 绕过门禁。
