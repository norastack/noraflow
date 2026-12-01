#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"

ANTIGRAVITY_DIR="${HOME}/.gemini/config/skills"
CLAUDE_DIR="${HOME}/.claude/skills"

MODE="install" # install | uninstall | status
DRY_RUN=false
TARGET="all"   # all | antigravity | claude

usage() {
  cat <<'EOF'
Usage: install-links.sh [options]

Symlink native noraflow skills from this source repository to Antigravity and/or Claude Code.

Options:
  --dry-run                Preview actions without creating or removing symlinks
  --status                 Show current symlink status across targets
  --uninstall              Remove noraflow symlinks pointing to this repository
  --target <all|antigravity|claude>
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
    TARGET_NAMES=("antigravity" "claude")
    TARGET_DIRS=("${ANTIGRAVITY_DIR}" "${CLAUDE_DIR}")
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
    echo "Error: Invalid --target '${TARGET}' (expected: all, antigravity, claude)" >&2
    exit 2
    ;;
esac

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
    src="${SKILLS_SRC}/${skill}"
    dst="${t_dir}/${skill}"

    if [[ "${MODE}" == "status" ]]; then
      if [[ -L "${dst}" ]]; then
        cur="$(readlink "${dst}")"
        if [[ "${cur}" == "${src}" ]]; then
          echo "  [OK]       ${skill} -> ${cur}"
        else
          echo "  [OTHER]    ${skill} -> ${cur} (expected ${src})"
        fi
      elif [[ -e "${dst}" ]]; then
        echo "  [CONFLICT] ${skill} exists as non-symlink (${dst})"
      else
        echo "  [MISSING]  ${skill}"
      fi
      continue
    fi

    if [[ "${MODE}" == "uninstall" ]]; then
      if [[ -L "${dst}" ]]; then
        cur="$(readlink "${dst}")"
        if [[ "${cur}" == "${src}" ]]; then
          if [[ "${DRY_RUN}" == true ]]; then
            echo "  [dry-run] rm ${dst}"
          else
            rm "${dst}"
            echo "  [REMOVED]  ${dst}"
          fi
        else
          echo "  [SKIP]     ${skill} points elsewhere (${cur})"
        fi
      else
        echo "  [SKIP]     ${skill} (not linked to this repo)"
      fi
      continue
    fi

    # MODE == install
    if [[ -L "${dst}" ]]; then
      cur="$(readlink "${dst}")"
      if [[ "${cur}" == "${src}" ]]; then
        echo "  [OK]       ${skill} already linked"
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
  done
done

if [[ ${CONFLICTS} -gt 0 ]]; then
  echo "Completed with ${CONFLICTS} conflict(s). Resolve manually and re-run." >&2
  exit 1
fi
