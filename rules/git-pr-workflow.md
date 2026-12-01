# Git Protected Branches & PR Workflow

1. **严禁直接推送 `main` / `develop`**：
   - 任何情况下都不允许执行 `git push origin main`、`git push origin develop`、`git push origin HEAD:main` 或向受保护分支 force-push，即使仓库本地尚未安装 `.git/hooks/pre-push` 或远端未开启 Branch Protection。
2. **统一走分支 + PR 流程**：
   - 所有改动与集成验收必须在独立分支（如 `feat/*`、`fix/*`、`chore/*`、`integration/*`）或独立 Git Worktree 中完成。
   - 推送时只推送当前开发/集成分支（如 `git push -u origin <branch>`），由 Pull Request 合入 `main` / `develop`；推送完成后主动提供可直接复用的 **PR Title & Description**（若本地已安装并登录 `gh` 且用户明确要求，可通过 `gh pr create` 创建 PR）。
3. **语义兜底（防止误解“推送并合入”）**：
   - 当用户要求“推送并合入 `main`”“合并发版”等表述时，默认理解为「推送功能/集成分支 + 创建/准备 PR 合入 `main`」，绝不直接在本地 merge 到 `main` 后直推 `origin/main`；除非用户明确、字面要求绕过 PR 直接推送受保护分支。
