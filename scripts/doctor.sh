#!/usr/bin/env bash
set -euo pipefail

export PATH="${HOME}/.local/bin:${HOME}/.g/go/bin:${HOME}/.npm-global/bin:${PATH}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "=== noraflow Environment & Conflict Doctor ==="
echo "Source Repo: ${REPO_ROOT}"
echo ""

echo "--- NoraFlow local metrics ---"
python3 -I -B "${REPO_ROOT}/skills/noraflow/metrics.py" status || echo "Metrics status unavailable"
echo ""
echo "--- 1. Core CLI Toolchain ---"
check_cli() {
  local name="$1"
  local required="$2"
  local ver_cmd="$3"
  if command -v "${name}" >/dev/null 2>&1; then
    local bin_path
    bin_path="$(command -v "${name}")"
    local ver
    ver="$(eval "${ver_cmd}" 2>/dev/null | head -n 1 || echo "installed")"
    printf "  [OK]      %-10s (%s) — %s\n" "${name}" "${bin_path}" "${ver}"
  else
    if [[ "${required}" == "required" ]]; then
      printf "  [MISSING] %-10s (REQUIRED)\n" "${name}"
    else
      printf "  [INFO]    %-10s (optional — not found)\n" "${name}"
    fi
  fi
}

check_cli "git"      "required" "git --version"
check_cli "node"     "required" "node -v"
check_cli "npm"      "required" "npm -v"
check_cli "openspec" "required" "openspec --version"
check_cli "invar"    "optional" "invar version"
check_cli "gh"       "optional" "gh --version"
check_cli "lark-cli" "optional" "lark-cli --version"
check_cli "claude"   "optional" "claude --version"
if command -v lark-cli >/dev/null 2>&1; then
  lark_status_raw="$(lark-cli auth status 2>&1 | head -c 8192 || true)"
  if command -v node >/dev/null 2>&1; then
    lark_summary="$(printf '%s' "${lark_status_raw}" | node -e '
      const fs = require("fs");
      const raw = fs.readFileSync(0, "utf8").trim();
      try {
        const d = JSON.parse(raw);
        const brand = d.brand || "unknown";
        const u = (d.identities && d.identities.user && d.identities.user.status) || "unknown";
        const b = (d.identities && d.identities.bot && d.identities.bot.status) || "unknown";
        console.log(`brand=${brand}, user=${u}, bot=${b}`);
      } catch {
        const first = (raw.split(/\r?\n/)[0] || "unavailable").slice(0, 120);
        console.log(first);
      }
    ' 2>/dev/null || echo "status check unavailable")"
  else
    lark_summary="$(printf '%s' "${lark_status_raw}" | head -n 1 | cut -c1-120)"
  fi
  printf "  [INFO]    lark-cli auth — %s\n" "${lark_summary}"
fi
echo ""

echo "--- 2. Invar MCP Configuration (Dual Client) ---"
AGY_MCP="${HOME}/.gemini/config/mcp_config.json"
if [[ -f "${AGY_MCP}" ]] && grep -q '"invar"' "${AGY_MCP}"; then
  echo "  [OK]   Antigravity MCP (${AGY_MCP}) has 'invar' configured"
else
  echo "  [INFO] Antigravity MCP (${AGY_MCP}) does not list 'invar' (skills fall back to invar CLI)"
fi

CLAUDE_HAS_INVAR=false
for cfg in "${HOME}/.claude.json" "${HOME}/.claude/settings.json" "${HOME}/.claude/settings.local.json"; do
  if [[ -f "${cfg}" ]] && grep -q '"invar"' "${cfg}"; then
    echo "  [OK]   Claude Code (${cfg}) has 'invar' configured"
    CLAUDE_HAS_INVAR=true
  fi
done
if [[ "${CLAUDE_HAS_INVAR}" == false ]]; then
  echo "  [INFO] Claude Code global config has no 'invar' MCP entry (per-repo .mcp.json via 'invar ide init' or CLI fallback will be used)"
fi
echo ""

echo "--- 3. Local Feishu PRD Registry (~/.config/noraflow/prd-registry.yaml) ---"
PRD_REG="${HOME}/.config/noraflow/prd-registry.yaml"
if [[ -f "${PRD_REG}" ]]; then
  prd_mode="$(stat -c '%a' "${PRD_REG}" 2>/dev/null || stat -f '%Lp' "${PRD_REG}" 2>/dev/null || echo "unknown")"
  if [[ "${prd_mode}" == "600" ]]; then
    echo "  [OK]   ${PRD_REG} exists (mode 600)"
  else
    echo "  [WARN] ${PRD_REG} exists with mode ${prd_mode} (expected 600 — run: chmod 600 ${PRD_REG})"
  fi
else
  echo "  [INFO] ${PRD_REG} not found (copy templates/prd-registry.example.yaml if using noraflow-prd)"
fi
echo ""

echo "--- 4. Guardrails (Global Rules, Helper Bins, PreToolUse Hooks & Repo pre-push) ---"
GLOBAL_GIT_RULE="${HOME}/.gemini/config/rules/git-pr-workflow.md"
if [[ -L "${GLOBAL_GIT_RULE}" ]]; then
  echo "  [OK]   Global rule linked: ${GLOBAL_GIT_RULE} -> $(readlink "${GLOBAL_GIT_RULE}")"
elif [[ -f "${GLOBAL_GIT_RULE}" ]]; then
  echo "  [OK]   Global rule present: ${GLOBAL_GIT_RULE} (local file)"
else
  echo "  [WARN] Global rule missing: ${GLOBAL_GIT_RULE} (install via: ./scripts/install-links.sh --with-rules)"
fi

GLOBAL_GOTEST_RULE="${HOME}/.gemini/config/rules/go-test-resource-guard.md"
if [[ -L "${GLOBAL_GOTEST_RULE}" ]]; then
  echo "  [OK]   Global rule linked: ${GLOBAL_GOTEST_RULE} -> $(readlink "${GLOBAL_GOTEST_RULE}")"
elif [[ -f "${GLOBAL_GOTEST_RULE}" ]]; then
  echo "  [OK]   Global rule present: ${GLOBAL_GOTEST_RULE} (local file)"
else
  echo "  [WARN] Global rule missing: ${GLOBAL_GOTEST_RULE} (install via: ./scripts/install-links.sh --with-rules)"
fi

for helper in go-test-guarded go-tool-guarded noraflow-pretool-go-test; do
  helper_path="${HOME}/.local/bin/${helper}"
  if [[ -x "${helper_path}" ]]; then
    echo "  [OK]   Helper executable: ${helper_path}"
  else
    echo "  [WARN] Helper missing/not executable: ${helper_path} (install via: ./scripts/install-links.sh)"
  fi
done

REPO_PRE_PUSH="${REPO_ROOT}/.git/hooks/pre-push"
if [[ -x "${REPO_PRE_PUSH}" ]]; then
  echo "  [OK]   noraflow repo hook executable: ${REPO_PRE_PUSH}"
elif [[ -e "${REPO_PRE_PUSH}" ]]; then
  echo "  [WARN] noraflow repo hook not executable: ${REPO_PRE_PUSH} (run: chmod +x ${REPO_PRE_PUSH})"
else
  echo "  [WARN] noraflow repo hook missing: ${REPO_PRE_PUSH} (install via: cp ${REPO_ROOT}/templates/githooks/pre-push ${REPO_PRE_PUSH} && chmod +x ${REPO_PRE_PUSH})"
fi
echo ""

echo "--- 5. noraflow Skill & Rule Symlink Status ---"
"${SCRIPT_DIR}/install-links.sh" --status
echo ""

echo "--- 6. Legacy Superpowers Overlap Check ---"
LEGACY_SUPERPOWERS=(
  brainstorming
  writing-plans
  executing-plans
  subagent-driven-development
  test-driven-development
  using-git-worktrees
  verification-before-completion
  requesting-code-review
  receiving-code-review
  finishing-a-development-branch
  systematic-debugging
  using-superpowers
  dispatching-parallel-agents
  diagnosing-superpowers
)

check_legacy_dir() {
  local label="$1"
  local dir="$2"
  local found=()
  if [[ -d "${dir}" ]]; then
    for s in "${LEGACY_SUPERPOWERS[@]}"; do
      if [[ -e "${dir}/${s}" || -L "${dir}/${s}" ]]; then
        found+=("${s}")
      fi
    done
  fi
  if [[ ${#found[@]} -gt 0 ]]; then
    echo "  [WARN] ${label} (${dir}) has ${#found[@]} legacy superpowers skill(s):"
    echo "         ${found[*]}"
    echo "         Advisory: once noraflow is installed and verified, consider removing those symlinks to prevent trigger overlap."
  else
    echo "  [OK]   ${label} (${dir}) has no overlapping legacy superpowers skills"
  fi
}

check_legacy_dir "Antigravity" "${HOME}/.gemini/config/skills"
check_legacy_dir "Claude Code" "${HOME}/.claude/skills"
