#!/usr/bin/env bash
# Run from the governed Go module root. No automatic staging or publishing.
set -euo pipefail

usage() {
  echo "Usage: finish-code-map.sh -- <final-test-command> [args...] | --check | --resume" >&2
  exit 2
}

case "${1:-}" in
  --check|--resume)
    [[ $# == 1 ]] || usage
    ;;
  --)
    shift
    [[ $# -gt 0 ]] || usage
    if [[ -n "${CI:-}" || -n "${GITHUB_ACTIONS:-}" ]]; then
      echo "CI is read-only. Use --check." >&2
      exit 2
    fi
    ;;
  *) usage ;;
esac

if [[ ! -f .invar/config.yaml ]]; then
  echo "Run from a project initialized with Invar." >&2
  exit 2
fi

# Exit 3 means the host session must continue. Errors and failed tests propagate.
require_semantics() {
  local status=0
  invar codemap semantics check || status=$?
  if [[ $status == 1 ]]; then
    echo "Agent continuation required. Read the invar-code-map skill and resolve these targets in this session." >&2
    invar codemap semantics plan --limit 12
    exit 3
  fi
  if [[ $status != 0 ]]; then exit "$status"; fi
}

if [[ "$1" == --resume ]]; then
  invar codemap check
  require_semantics
elif [[ "$1" == --check ]]; then
  invar codemap check
  invar codemap graph --format entries >/dev/null
  invar codemap semantics check
  outputs=(.invar/codemap/{index,symbols,dependencies,calls,references,implementations}.json docs/codemap/index.html)
  for config in docs/codemap/{views,scope,semantics}.json; do
    if [[ -f "$config" ]] || git ls-files --error-unmatch -- "$config" >/dev/null 2>&1; then
      outputs+=("$config")
    fi
  done
  git ls-files --error-unmatch -- "${outputs[@]}" >/dev/null
  git diff --exit-code --stat -- "${outputs[@]}"
else
  "$@"
  invar codemap update
  invar codemap check
  invar codemap graph --format entries >/dev/null
  require_semantics
fi
