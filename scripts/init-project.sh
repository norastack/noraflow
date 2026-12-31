#!/usr/bin/env bash
set -euo pipefail

export PATH="${HOME}/.local/bin:${HOME}/.g/go/bin:${HOME}/.npm-global/bin:${PATH}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
AGENTS_TMPL="${REPO_ROOT}/templates/AGENTS.md.tmpl"
PRE_PUSH_TMPL="${REPO_ROOT}/templates/githooks/pre-push"

TARGET_DIR="."
WITH_INVAR=false
INVAR_PRESET="hexagonal-go"
DRY_RUN=false

usage() {
  cat <<'EOF'
Usage: init-project.sh [target-dir] [options]

Bootstrap noraflow (OpenSpec + AGENTS.md + staged checks + pre-push guard + optional Invar governance) in a project repository.

Options:
  --with-invar            Also initialize .invar/ and install Invar IDE/Git hooks
  --preset <name>         Invar preset for `invar init --preset` (default: hexagonal-go)
  --dry-run               Preview commands without modifying the target repository
  -h, --help              Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-invar)
      WITH_INVAR=true
      shift
      ;;
    --preset)
      [[ $# -ge 2 ]] || { echo "Error: --preset requires a value" >&2; exit 2; }
      INVAR_PRESET="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    -*)
      echo "Error: Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
    *)
      TARGET_DIR="$1"
      shift
      ;;
  esac
done

if [[ ! -d "${TARGET_DIR}" ]]; then
  echo "Error: Target directory does not exist: ${TARGET_DIR}" >&2
  exit 1
fi

TARGET_ABS="$(cd "${TARGET_DIR}" && pwd)"
PROJECT_NAME="$(basename "${TARGET_ABS}")"

run_cmd() {
  if [[ "${DRY_RUN}" == true ]]; then
    echo "  [dry-run] (cd ${TARGET_ABS} && $*)"
  else
    (cd "${TARGET_ABS}" && "$@")
  fi
}

echo "=== Initializing noraflow in ${TARGET_ABS} ==="

# 1. OpenSpec initialization (skills-free so native noraflow skills own the workflow)
if ! command -v openspec >/dev/null 2>&1; then
  echo "Error: 'openspec' CLI not found on PATH. Install with: npm install -g @fission-ai/openspec@latest" >&2
  exit 1
fi

if [[ -d "${TARGET_ABS}/openspec" ]]; then
  echo "  [SKIP] openspec/ already exists"
else
  echo "  [STEP] Initializing openspec/ (--tools none --no-animation)..."
  run_cmd openspec init --tools none --no-animation
fi

# 2. Non-destructive AGENTS.md scaffold (run before `invar ide init` so Invar losslessly appends its anchor block)
if [[ -e "${TARGET_ABS}/AGENTS.md" || -L "${TARGET_ABS}/AGENTS.md" ]]; then
  echo "  [SKIP] AGENTS.md already exists (see ${AGENTS_TMPL} if you want to merge noraflow notes)"
else
  if [[ "${DRY_RUN}" == true ]]; then
    echo "  [dry-run] render ${AGENTS_TMPL} -> ${TARGET_ABS}/AGENTS.md (PROJECT_NAME=${PROJECT_NAME})"
  else
    sed "s|<PROJECT_NAME>|${PROJECT_NAME}|g" "${AGENTS_TMPL}" > "${TARGET_ABS}/AGENTS.md"
    echo "  [CREATED] ${TARGET_ABS}/AGENTS.md (fill in your Build/Test/Lint commands)"
  fi
fi

# 3. Never write to an inactive hooks directory or a shared custom location.
DEFAULT_HOOKS=false
CUSTOM_HOOKS=false
if [[ -d "${TARGET_ABS}/.git" ]]; then
  if [[ -L "$TARGET_ABS/.git/hooks" ]] || git -C "$TARGET_ABS" config --get core.hooksPath >/dev/null 2>&1; then
    CUSTOM_HOOKS=true
    echo "  [SKIP] Custom core.hooksPath or linked hooks directory. Keep the active hook directory and chain the staged checks and pre-push guard there."
  else
    DEFAULT_HOOKS=true
  fi
else
  echo "  [SKIP] No local .git directory. Leave shared worktree hooks unchanged."
fi
if [[ "$DEFAULT_HOOKS" == true ]]; then
  GIT_HOOKS_DIR="${TARGET_ABS}/.git/hooks"
  GIT_PRE_PUSH="${GIT_HOOKS_DIR}/pre-push"
  if [[ -e "${GIT_PRE_PUSH}" || -L "${GIT_PRE_PUSH}" ]]; then
    echo "  [SKIP] .git/hooks/pre-push already exists (compare with ${PRE_PUSH_TMPL} to verify main/develop protection)"
  elif [[ "${DRY_RUN}" == true ]]; then
    echo "  [dry-run] install -m 0755 ${PRE_PUSH_TMPL} ${GIT_PRE_PUSH}"
  else
    mkdir -p "${GIT_HOOKS_DIR}"
    cp "${PRE_PUSH_TMPL}" "${GIT_PRE_PUSH}"
    chmod +x "${GIT_PRE_PUSH}"
    echo "  [INSTALLED] ${GIT_PRE_PUSH}"
  fi
fi

# A new ungoverned repository still gets the lightweight index checks.
if [[ "${WITH_INVAR}" != true && "$DEFAULT_HOOKS" == true ]]; then
  staged_hook="${TARGET_ABS}/.git/hooks/pre-commit"
  if [[ -e "$staged_hook" || -L "$staged_hook" ]]; then
    echo "  [SKIP] Existing pre-commit hook preserved"
  elif [[ "${DRY_RUN}" == true ]]; then
    echo "  [dry-run] install staged checks to ${staged_hook}"
  else
    install -m 0755 "${REPO_ROOT}/templates/githooks/pre-commit" "$staged_hook"
  fi
fi

# 4. Optional Invar initialization (appends `<!-- BEGIN invar -->` anchor into AGENTS.md)
if [[ "${WITH_INVAR}" == true ]]; then
  if ! command -v invar >/dev/null 2>&1; then
    echo "Error: --with-invar requested, but 'invar' CLI not found on PATH." >&2
    exit 1
  fi
  if [[ -f "${TARGET_ABS}/.invar/config.yaml" ]]; then
    if [[ -f "${TARGET_ABS}/.invar/codemap/index.json" ]]; then
      echo "  [SKIP] Keeping the existing Git Code Map and Invar contracts"
    else
      echo "  [STEP] Creating the initial Git Code Map without replacing Invar contracts..."
      run_cmd invar codemap update
    fi
  else
    echo "  [STEP] Initializing .invar/ (preset=${INVAR_PRESET})..."
    run_cmd invar init --preset "${INVAR_PRESET}"
  fi
  echo "  [STEP] Configuring Invar IDE & Git hooks..."
  if [[ "$CUSTOM_HOOKS" != true ]]; then
    run_cmd invar ide init --ide all --hooks --git-hooks
  else
    run_cmd invar ide init --ide all --hooks
    echo "  [INFO] To chain staged Invar checks use ${REPO_ROOT}/templates/githooks/pre-commit"
  fi

  # Wire .invar/hooks/pre-commit into .git/hooks/pre-commit non-destructively
  if [[ "$DEFAULT_HOOKS" == true ]]; then
    INVAR_PRE_COMMIT="${TARGET_ABS}/.invar/hooks/pre-commit"
    GIT_PRE_COMMIT="${TARGET_ABS}/.git/hooks/pre-commit"
    if [[ "${DRY_RUN}" == true ]]; then
      if [[ -e "${GIT_PRE_COMMIT}" || -L "${GIT_PRE_COMMIT}" ]]; then
        if grep -q 'invar' "${GIT_PRE_COMMIT}" 2>/dev/null; then
          echo "  [dry-run] .git/hooks/pre-commit already references invar (skip)"
        else
          echo "  [dry-run] .git/hooks/pre-commit exists without invar; would leave untouched and print chaining instructions"
        fi
      else
        echo "  [dry-run] if .invar/hooks/pre-commit exists, install -m 0755 ${INVAR_PRE_COMMIT} ${GIT_PRE_COMMIT}"
      fi
    elif [[ -f "${INVAR_PRE_COMMIT}" ]]; then
      if [[ ! -e "${GIT_PRE_COMMIT}" && ! -L "${GIT_PRE_COMMIT}" ]]; then
        mkdir -p "${TARGET_ABS}/.git/hooks"
        cp "${INVAR_PRE_COMMIT}" "${GIT_PRE_COMMIT}"
        chmod +x "${GIT_PRE_COMMIT}"
        echo "  [INSTALLED] ${GIT_PRE_COMMIT} (from .invar/hooks/pre-commit)"
      elif grep -q 'invar' "${GIT_PRE_COMMIT}" 2>/dev/null; then
        echo "  [SKIP] .git/hooks/pre-commit already invokes invar"
      else
        echo "  [WARN] .git/hooks/pre-commit already exists without invar; leaving untouched."
        echo "         To chain Invar staged checks into your existing pre-commit hook, append:"
        echo "           ./.invar/hooks/pre-commit"
      fi
    fi
  fi
fi

if [[ "$WITH_INVAR" == true && "$DRY_RUN" != true && -f "$TARGET_ABS/.invar/codemap/index.json" ]]; then
  if grep -q '"semantics":' "$TARGET_ABS/.invar/codemap/index.json"; then
    echo "  [STEP] Checking the current session's business analysis queue..."
    run_cmd "$REPO_ROOT/scripts/finish-code-map.sh" --resume
  else
    echo "  [INFO] Existing pre-semantics map preserved. Upgrade at authorized completion."
  fi
fi
echo "=== Done ==="
