#!/usr/bin/env bash
set -euo pipefail

export PATH="${HOME}/.local/bin:${HOME}/.npm-global/bin:${PATH}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "=== noraflow Environment & Conflict Doctor ==="
echo "Source Repo: ${REPO_ROOT}"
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
check_cli "claude"   "optional" "claude --version"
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
  echo "  [OK]   ${PRD_REG} exists"
else
  echo "  [INFO] ${PRD_REG} not found (copy templates/prd-registry.example.yaml if using noraflow-prd)"
fi
echo ""

echo "--- 4. noraflow Skill Symlink Status ---"
"${SCRIPT_DIR}/install-links.sh" --status
echo ""

echo "--- 5. Legacy Superpowers Overlap Check ---"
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
