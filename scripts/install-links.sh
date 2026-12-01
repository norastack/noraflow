#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"
RULES_SRC="${REPO_ROOT}/rules"

ANTIGRAVITY_DIR="${HOME}/.gemini/config/skills"
ANTIGRAVITY_RULES_DIR="${HOME}/.gemini/config/rules"
CLAUDE_DIR="${HOME}/.claude/skills"

MODE="install" # install | uninstall | status
DRY_RUN=false
WITH_RULES=false
TARGET="all"   # all | antigravity | claude

usage() {
  cat <<'EOF'
Usage: install-links.sh [options]

Symlink native noraflow skills (and optionally global rules) from this source repository to Antigravity and/or Claude Code.

Options:
  --dry-run                Preview actions without creating or removing symlinks
  --status                 Show current symlink status across targets (includes rules status)
  --uninstall              Remove noraflow symlinks pointing to this repository
  --with-rules             Also link/unlink rules/*.md into ~/.gemini/config/rules/ (non-destructive)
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
    --with-rules)
      WITH_RULES=true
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
      src="${RULES_SRC}/${rule}"
      dst="${ANTIGRAVITY_RULES_DIR}/${rule}"

      if [[ "${MODE}" == "status" ]]; then
        if [[ -L "${dst}" ]]; then
          cur="$(readlink "${dst}")"
          if [[ "${cur}" == "${src}" ]]; then
            echo "  [OK]       ${rule} -> ${cur}"
          else
            echo "  [OTHER]    ${rule} -> ${cur} (expected ${src})"
          fi
        elif [[ -e "${dst}" ]]; then
          echo "  [CONFLICT] ${rule} exists as non-symlink (${dst})"
        else
          echo "  [MISSING]  ${rule} (enable with: ./scripts/install-links.sh --with-rules)"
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
            echo "  [SKIP]     ${rule} points elsewhere (${cur})"
          fi
        else
          echo "  [SKIP]     ${rule} (not linked to this repo)"
        fi
        continue
      fi

      # MODE == install (--with-rules)
      if [[ -L "${dst}" ]]; then
        cur="$(readlink "${dst}")"
        if [[ "${cur}" == "${src}" ]]; then
          echo "  [OK]       ${rule} already linked"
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
  fi
fi

if [[ ${CONFLICTS} -gt 0 ]]; then
  echo "Completed with ${CONFLICTS} conflict(s). Resolve manually and re-run." >&2
  exit 1
fi
