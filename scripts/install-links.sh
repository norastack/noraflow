#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"
RULES_SRC="${REPO_ROOT}/rules"
SCRIPTS_SRC="${REPO_ROOT}/scripts"

ANTIGRAVITY_DIR="${HOME}/.gemini/config/skills"
ANTIGRAVITY_RULES_DIR="${HOME}/.gemini/config/rules"
CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-${HOME}/.claude}/skills"
CODEX_DIR="${HOME}/.agents/skills"
INIT_ONLY=false
LOCAL_BIN_DIR="${HOME}/.local/bin"

CLAUDE_SETTINGS="${HOME}/.claude/settings.json"
CODEX_HOOKS="${HOME}/.codex/hooks.json"
HOOK_BIN_PATH="${LOCAL_BIN_DIR}/noraflow-pretool-go-test"

MODE="install" # install | uninstall | status
DRY_RUN=false
WITH_RULES=false
WITH_HOOKS=false
TARGET="all"   # all | antigravity | claude | codex

usage() {
  cat <<'EOF'
Usage: install-links.sh [options]

Symlink native noraflow skills, CLI helper scripts (~/.local/bin), and optionally
global rules & PreToolUse hooks from this source repository to Antigravity, Claude Code, and Codex.

Options:
  --dry-run                Preview actions without creating or removing symlinks/configs
  --status                 Show current symlink, rule, helper bin, and hook status
  --uninstall              Remove noraflow symlinks (and hooks when --with-hooks is set)
  --with-rules             Also link/unlink rules/*.md into ~/.gemini/config/rules/ (non-destructive)
  --with-hooks             Include Invar post-init notification and, unless --invar-init-only, the go-test guard
  --invar-init-only        Manage only the global Invar handoff, including guidance and optional hooks
  --target <all|antigravity|claude|codex>
                           Target client(s) (default: all)
  -h, --help               Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    --status)
      MODE="status"
      shift
      ;;
    --uninstall)
      MODE="uninstall"
      shift
      ;;
    --with-rules)
      WITH_RULES=true
      shift
      ;;
    --with-hooks)
      WITH_HOOKS=true
      shift
      ;;
    --invar-init-only)
      INIT_ONLY=true
      shift
      ;;
    --target)
      [[ $# -ge 2 ]] || { echo "Error: --target requires a value" >&2; exit 2; }
      TARGET="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

case "${TARGET}" in
  all)
    TARGET_NAMES=("antigravity" "claude" "codex")
    TARGET_DIRS=("${ANTIGRAVITY_DIR}" "${CLAUDE_DIR}" "${CODEX_DIR}")
    ;;
  codex)
    TARGET_NAMES=("codex")
    TARGET_DIRS=("${CODEX_DIR}")
    ;;
  antigravity)
    TARGET_NAMES=("antigravity")
    TARGET_DIRS=("${ANTIGRAVITY_DIR}")
    ;;
  claude)
    TARGET_NAMES=("claude")
    TARGET_DIRS=("${CLAUDE_DIR}")
    ;;
  *)
    echo "Error: Invalid --target '${TARGET}' (expected: all, antigravity, claude, codex)" >&2
    exit 2
    ;;
esac

if [[ "$TARGET" != antigravity ]]; then
  handoff_args=(--target "$TARGET" --mode "$MODE")
  if [[ "$WITH_HOOKS" == true || "$MODE" == uninstall ]]; then handoff_args+=(--with-hooks); fi
  if [[ "$DRY_RUN" == true ]]; then handoff_args+=(--dry-run); fi
  if ! python3 -I -B "$SCRIPTS_SRC/manage-invar-init.py" "${handoff_args[@]}"; then
    if [[ "$MODE" != status || "$INIT_ONLY" == true ]]; then exit 1; fi
  fi
elif [[ "$INIT_ONLY" == true ]]; then
  echo "invar-init supports Codex and Claude Code" >&2
  exit 2
fi
if [[ "$INIT_ONLY" == true ]]; then exit 0; fi

if [[ ! -d "${SKILLS_SRC}" ]]; then
  echo "Error: Skills source directory not found: ${SKILLS_SRC}" >&2
  exit 1
fi

SKILLS=()
for skill_dir in "${SKILLS_SRC}"/*; do
  if [[ -d "${skill_dir}" && -f "${skill_dir}/SKILL.md" ]]; then
    SKILLS+=("$(basename "${skill_dir}")")
  fi
done

if [[ ${#SKILLS[@]} -eq 0 ]]; then
  echo "Error: No valid skills found under ${SKILLS_SRC}" >&2
  exit 1
fi

CONFLICTS=0

manage_symlink() {
  local label="$1"
  local src="$2"
  local dst="$3"
  local missing_hint="${4:-}"

  if [[ "${MODE}" == "status" ]]; then
    if [[ -L "${dst}" ]]; then
      local cur
      cur="$(readlink "${dst}")"
      if [[ "${cur}" == "${src}" ]]; then
        echo "  [OK]       ${label} -> ${cur}"
      else
        echo "  [OTHER]    ${label} -> ${cur} (expected ${src})"
      fi
    elif [[ -e "${dst}" ]]; then
      echo "  [CONFLICT] ${label} exists as non-symlink (${dst})"
    else
      if [[ -n "${missing_hint}" ]]; then
        echo "  [MISSING]  ${label} (${missing_hint})"
      else
        echo "  [MISSING]  ${label}"
      fi
    fi
    return 0
  fi

  if [[ "${MODE}" == "uninstall" ]]; then
    if [[ -L "${dst}" ]]; then
      local cur
      cur="$(readlink "${dst}")"
      if [[ "${cur}" == "${src}" ]]; then
        if [[ "${DRY_RUN}" == true ]]; then
          echo "  [dry-run] rm ${dst}"
        else
          rm "${dst}"
          echo "  [REMOVED]  ${dst}"
        fi
      else
        echo "  [SKIP]     ${label} points elsewhere (${cur})"
      fi
    else
      echo "  [SKIP]     ${label} (not linked to this repo)"
    fi
    return 0
  fi

  # MODE == install
  if [[ -L "${dst}" ]]; then
    local cur
    cur="$(readlink "${dst}")"
    if [[ "${cur}" == "${src}" ]]; then
      echo "  [OK]       ${label} already linked"
    else
      if [[ "${DRY_RUN}" == true ]]; then
        echo "  [dry-run] update symlink ${dst} -> ${src} (was ${cur})"
      else
        ln -sfn "${src}" "${dst}"
        echo "  [UPDATED]  ${dst} -> ${src}"
      fi
    fi
  elif [[ -e "${dst}" ]]; then
    echo "  [CONFLICT] ${dst} exists and is NOT a symlink; refusing to overwrite" >&2
    CONFLICTS=$((CONFLICTS + 1))
  else
    if [[ "${DRY_RUN}" == true ]]; then
      echo "  [dry-run] ln -s ${src} ${dst}"
    else
      ln -s "${src}" "${dst}"
      echo "  [LINKED]   ${dst} -> ${src}"
    fi
  fi
}

for idx in "${!TARGET_NAMES[@]}"; do
  t_name="${TARGET_NAMES[$idx]}"
  t_dir="${TARGET_DIRS[$idx]}"
  echo "=== Target: ${t_name} (${t_dir}) ==="

  if [[ "${MODE}" == "install" && ! -d "${t_dir}" ]]; then
    if [[ "${DRY_RUN}" == true ]]; then
      echo "  [dry-run] mkdir -p ${t_dir}"
    else
      mkdir -p "${t_dir}"
    fi
  fi

  for skill in "${SKILLS[@]}"; do
    manage_symlink "${skill}" "${SKILLS_SRC}/${skill}" "${t_dir}/${skill}"
  done
done

# Helper binaries (~/.local/bin)
BIN_NAMES=("go-test-guarded" "go-tool-guarded" "noraflow-pretool-go-test")
BIN_SRCS=("${SCRIPTS_SRC}/go-test-guarded.sh" "${SCRIPTS_SRC}/go-tool-guarded.sh" "${SCRIPTS_SRC}/pretool-guard-go-test.sh")

echo "=== Target: local-bin (${LOCAL_BIN_DIR}) ==="
if [[ "${MODE}" == "install" && ! -d "${LOCAL_BIN_DIR}" ]]; then
  if [[ "${DRY_RUN}" == true ]]; then
    echo "  [dry-run] mkdir -p ${LOCAL_BIN_DIR}"
  else
    mkdir -p "${LOCAL_BIN_DIR}"
  fi
fi
for idx in "${!BIN_NAMES[@]}"; do
  b_name="${BIN_NAMES[$idx]}"
  b_src="${BIN_SRCS[$idx]}"
  if [[ -f "${b_src}" ]]; then
    manage_symlink "${b_name}" "${b_src}" "${LOCAL_BIN_DIR}/${b_name}"
  fi
done

# Optional global rules linking (Antigravity: ~/.gemini/config/rules/)
if [[ ( "${TARGET}" == "all" || "${TARGET}" == "antigravity" ) && ( "${WITH_RULES}" == true || "${MODE}" == "status" ) && -d "${RULES_SRC}" ]]; then
  RULES=()
  for rule_file in "${RULES_SRC}"/*.md; do
    if [[ -f "${rule_file}" ]]; then
      RULES+=("$(basename "${rule_file}")")
    fi
  done

  if [[ ${#RULES[@]} -gt 0 ]]; then
    echo "=== Target: antigravity-rules (${ANTIGRAVITY_RULES_DIR}) ==="

    if [[ "${MODE}" == "install" && ! -d "${ANTIGRAVITY_RULES_DIR}" ]]; then
      if [[ "${DRY_RUN}" == true ]]; then
        echo "  [dry-run] mkdir -p ${ANTIGRAVITY_RULES_DIR}"
      else
        mkdir -p "${ANTIGRAVITY_RULES_DIR}"
      fi
    fi

    for rule in "${RULES[@]}"; do
      manage_symlink "${rule}" "${RULES_SRC}/${rule}" "${ANTIGRAVITY_RULES_DIR}/${rule}" "enable with: ./scripts/install-links.sh --with-rules"
    done
  fi
fi

# Optional PreToolUse hook registration (Claude Code & Codex CLI)
manage_json_hook() {
  local label="$1"
  local cfg_path="$2"
  local matcher="$3"
  local hook_cmd="$4"

  if ! command -v python3 >/dev/null 2>&1; then
    echo "  [WARN]     ${label}: python3 not found; skipping hook JSON management (${cfg_path})"
    return 0
  fi

  python3 - "${MODE}" "${DRY_RUN}" "${label}" "${cfg_path}" "${matcher}" "${hook_cmd}" <<'PY'
import json
import os
import sys
import tempfile

mode, dry_run_s, label, cfg_path, matcher, hook_cmd = sys.argv[1:7]
dry_run = dry_run_s == "true"
cfg_dir = os.path.dirname(cfg_path)


def has_entry(pre_list):
    for grp in pre_list:
        if not isinstance(grp, dict):
            continue
        for h in grp.get("hooks", []):
            if isinstance(h, dict) and hook_cmd in str(h.get("command", "")):
                return True
    return False


if not os.path.exists(cfg_path):
    if mode == "status":
        if os.path.isdir(cfg_dir):
            print(f"  [MISSING]  {label} ({cfg_path} not found; enable with: ./scripts/install-links.sh --with-hooks)")
        else:
            print(f"  [SKIP]     {label} ({cfg_dir} not installed)")
        sys.exit(0)
    if mode == "uninstall":
        print(f"  [SKIP]     {label} ({cfg_path} not found)")
        sys.exit(0)
    if not os.path.isdir(cfg_dir):
        print(f"  [SKIP]     {label} ({cfg_dir} not installed)")
        sys.exit(0)
    data = {}
else:
    try:
        with open(cfg_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise ValueError("top-level JSON is not an object")
    except Exception as exc:
        print(f"  [CONFLICT] {label} ({cfg_path}) invalid JSON: {exc}", file=sys.stderr)
        sys.exit(3)

hooks = data.get("hooks")
if not isinstance(hooks, dict):
    hooks = {}
pre_list = hooks.get("PreToolUse")
if not isinstance(pre_list, list):
    pre_list = []

present = has_entry(pre_list)

if mode == "status":
    if present:
        print(f"  [OK]       {label} PreToolUse hook registered ({cfg_path})")
    else:
        print(f"  [MISSING]  {label} PreToolUse hook ({cfg_path}; enable with: ./scripts/install-links.sh --with-hooks)")
    sys.exit(0)

if mode == "uninstall":
    if not present:
        print(f"  [SKIP]     {label} PreToolUse hook not present ({cfg_path})")
        sys.exit(0)
    new_pre = []
    for grp in pre_list:
        if not isinstance(grp, dict):
            new_pre.append(grp)
            continue
        sub = [h for h in grp.get("hooks", []) if not (isinstance(h, dict) and hook_cmd in str(h.get("command", "")))]
        if sub:
            g_copy = dict(grp)
            g_copy["hooks"] = sub
            new_pre.append(g_copy)
    if dry_run:
        print(f"  [dry-run] remove noraflow PreToolUse hook from {cfg_path}")
        sys.exit(0)
    hooks["PreToolUse"] = new_pre
    data["hooks"] = hooks
    fd, tmp_path = tempfile.mkstemp(dir=cfg_dir, prefix=".noraflow-hook-", suffix=".tmp")
    try:
        st_mode = os.stat(cfg_path).st_mode & 0o777
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.chmod(tmp_path, st_mode)
        os.replace(tmp_path, cfg_path)
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
    print(f"  [REMOVED]  {label} PreToolUse hook from {cfg_path}")
    sys.exit(0)

# mode == install
if present:
    print(f"  [OK]       {label} PreToolUse hook already registered ({cfg_path})")
    sys.exit(0)

new_group = {
    "matcher": matcher,
    "hooks": [
        {
            "type": "command",
            "command": hook_cmd,
            "timeout": 5,
        }
    ],
}
if dry_run:
    print(f"  [dry-run] add noraflow PreToolUse hook ({matcher}) to {cfg_path}")
    sys.exit(0)

pre_list.append(new_group)
hooks["PreToolUse"] = pre_list
data["hooks"] = hooks
st_mode = (os.stat(cfg_path).st_mode & 0o777) if os.path.exists(cfg_path) else 0o600
fd, tmp_path = tempfile.mkstemp(dir=cfg_dir, prefix=".noraflow-hook-", suffix=".tmp")
try:
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.chmod(tmp_path, st_mode)
    os.replace(tmp_path, cfg_path)
finally:
    if os.path.exists(tmp_path):
        os.unlink(tmp_path)
print(f"  [HOOKED]   {label} PreToolUse hook added to {cfg_path}")
PY
}

if [[ "${WITH_HOOKS}" == true || "${MODE}" == "status" ]]; then
  echo "=== Target: pretool-hooks (go test -race guard) ==="
  if [[ "${TARGET}" == "all" || "${TARGET}" == "claude" ]]; then
    manage_json_hook "claude" "${CLAUDE_SETTINGS}" "Bash" "${HOOK_BIN_PATH}" || CONFLICTS=$((CONFLICTS + 1))
  fi
  if [[ "${TARGET}" == "all" || "${TARGET}" == codex ]]; then
    if [[ -d "$HOME/.codex-desktop" ]]; then
      manage_json_hook "codex-desktop" "$HOME/.codex-desktop/hooks.json" '^(Bash|shell|exec_command)$' "${HOOK_BIN_PATH}" || CONFLICTS=$((CONFLICTS + 1))
    fi
    manage_json_hook "codex" "${CODEX_HOOKS}" '^(Bash|shell|exec_command)$' "${HOOK_BIN_PATH}" || CONFLICTS=$((CONFLICTS + 1))
  fi
fi

if [[ ${CONFLICTS} -gt 0 ]]; then
  echo "Completed with ${CONFLICTS} conflict(s). Resolve manually and re-run." >&2
  exit 1
fi
