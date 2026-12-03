---
trigger: always_on
---

# Go Test Concurrency & Host Resource Guard

1. **禁止多 Session 直接并发裸跑 `go test -race`**：
   - 本地开发环境中，所有 `go test`（尤其是携带 `-race` 或全量 `./...`）必须通过 `go-test-guarded`（非登录 Shell 未包含 `~/.local/bin` 时使用 `~/.local/bin/go-test-guarded`）、仓库 `make test` 或 `invar verify` 执行，由统一的跨 Session `flock` 锁与宿主机资源水位门禁控制准入（默认 `-race` 排他锁 + `MemAvailable >= 4 GiB` + 内存 PSI `some < 10%` / `full < 2%` + `load1 <= 0.85 × nproc` + 自动限流 `-p 4`）。
2. **测试阶段分层（减少无谓 `-race` 争抢）**：
   - **TDD / 调试迭代期（`noraflow-build` / `noraflow-debug`）**：默认**不加 `-race`**，只跑受影响包或定向 `-run` 单测（如 `go-test-guarded ./internal/foo/... -run TestBar`）。
   - **验收期（`noraflow-verify` / 并发敏感改动）**：再统一执行带 `-race` 的测试、仓库 `make test` 或 `invar verify`。
3. **排队纪律**：
   - 当终端输出 `[go-test-guard] waiting ...` 或 `[go-test-guard] host busy, deferring go test ...` 时，说明宿主机正在运行其他 Session 的测试或内存/换页压力偏高，属于正常流控排队；**严禁中止后裸跑重试，也不要并发再开第二个测试命令**。
   - 仅在明确确认宿主机空闲且有特殊调试诉求时，才允许显式传入 `GO_TEST_GUARD=off` 绕过门禁。
