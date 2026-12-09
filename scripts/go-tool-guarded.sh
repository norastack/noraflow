#!/usr/bin/env bash
# Resource-aware cross-session wrapper for memory-heavy Go/build/analysis tools
# (e.g., `govulncheck ./...`, `golangci-lint run`, `go build ./...`, `go vet ./...`).
# Shares the same POSIX flock, host pressure gate, Go runtime caps, and systemd user
# cgroup memory/swap ceiling as `go-test-guarded` and `invar verify`.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: go-tool-guarded <command> [args...]

Examples:
  go-tool-guarded govulncheck ./...
  go-tool-guarded golangci-lint run
  go-tool-guarded go build ./cmd/... ./internal/... ./pkg/...

Environment variables (shared with go-test-guarded):
  GO_TEST_GUARD               Set to 0/false/off/no to bypass guard
  GO_TEST_GUARD_MODE          Lock mode: exclusive (default) | shared
  GO_TEST_LOCK_FILE           Shared flock path (default: /tmp/noraflow-go-test-<uid>.lock)
  GO_TEST_MIN_AVAIL_MB_RACE   Min MemAvailable MiB for exclusive tools (default: 4096)
  GO_TEST_MIN_AVAIL_MB        Min MemAvailable MiB for shared tools (default: 2048)
  GO_TEST_MAX_MEM_PSI_SOME    Max /proc/pressure/memory some avg10 % (default: 10.0)
  GO_TEST_MAX_MEM_PSI_FULL    Max /proc/pressure/memory full avg10 % (default: 2.0)
  GO_TEST_MAX_LOAD_RATIO      Max load1 / nproc ratio (default: 0.85)
  GO_TEST_WAIT_TIMEOUT        Max seconds waiting for lock/resources (default: 300)
  GO_TEST_POLL_INTERVAL       Base polling seconds while waiting (default: 4)
  GO_TEST_GOMAXPROCS          Default GOMAXPROCS when unset (or `off` to skip)
  GO_TEST_GOGC                Default GOGC when unset (or `off` to skip)
  GO_TEST_GOMEMLIMIT          Default GOMEMLIMIT when unset (or `off` to skip)
  GO_TEST_CGROUP              Set to 0/false/off/no to disable systemd-run user cgroup containment
  GO_TEST_CGROUP_MEM_HIGH     Override cgroup MemoryHigh (default: ~50% MemTotal, or `off`)
  GO_TEST_CGROUP_MEM_MAX      Override cgroup MemoryMax (default: ~65% MemTotal, or `off`)
  GO_TEST_CGROUP_SWAP_MAX     Override cgroup MemorySwapMax (default: 2G, or `off`)
  GO_TEST_NICE                nice increment or `off` (default: 10)
  GO_TEST_IONICE              Set to 0 to skip ionice best-effort priority (default: 1)
EOF
}

if [[ $# -eq 0 || "${1:-}" == "--guard-help" ]]; then
  usage
  exit 0
fi

is_truthy() {
  case "${1,,}" in
    1|true|yes|on) return 0 ;;
    *) return 1 ;;
  esac
}

is_falsy() {
  case "${1,,}" in
    0|false|no|off) return 0 ;;
    *) return 1 ;;
  esac
}

# Ensure standard Go binary locations are on PATH for non-login shells
for cand_dir in "${HOME}/.g/go/bin" "${HOME}/go/bin" "/usr/local/go/bin"; do
  if [[ -d "${cand_dir}" && ":${PATH}:" != *":${cand_dir}:"* ]]; then
    export PATH="${cand_dir}:${PATH}"
  fi
done

# Infer GOPATH when unset inside <gopath>/src/...
if [[ -z "${GOPATH:-}" && -z "${GOMODCACHE:-}" && "${PWD}/" == */src/* ]]; then
  INFERRED_GOPATH="${PWD%%/src/*}"
  if [[ -d "${INFERRED_GOPATH}/pkg/mod" ]]; then
    export GOPATH="${INFERRED_GOPATH}"
    if [[ -d "${INFERRED_GOPATH}/bin" && ":${PATH}:" != *":${INFERRED_GOPATH}/bin:"* ]]; then
      export PATH="${INFERRED_GOPATH}/bin:${PATH}"
    fi
  fi
fi

if is_truthy "${CI:-}" || is_falsy "${GO_TEST_GUARD:-1}"; then
  exec "$@"
fi

LOCK_MODE="exclusive"
case "${GO_TEST_GUARD_MODE:-}" in
  exclusive|shared) LOCK_MODE="${GO_TEST_GUARD_MODE}" ;;
esac

detect_nproc() {
  local n=""
  n="$(nproc 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)"
  if [[ ! "${n}" =~ ^[0-9]+$ || "${n}" -lt 1 ]]; then
    n=4
  fi
  printf '%s\n' "${n}"
}

read_mem_total_mb() {
  if [[ -r /proc/meminfo ]]; then
    awk '/^MemTotal:/ { print int($2 / 1024); exit }' /proc/meminfo
  fi
}

read_mem_avail_mb() {
  if [[ -r /proc/meminfo ]]; then
    awk '/^MemAvailable:/ { print int($2 / 1024); exit }' /proc/meminfo
  fi
}

read_mem_psi() {
  if [[ -r /proc/pressure/memory ]]; then
    awk '
      /^some / { for (i=1; i<=NF; i++) if ($i ~ /^avg10=/) { split($i, a, "="); s=a[2] } }
      /^full / { for (i=1; i<=NF; i++) if ($i ~ /^avg10=/) { split($i, a, "="); f=a[2] } }
      END { if (s != "" || f != "") printf "%s %s\n", (s==""?"0":s), (f==""?"0":f) }
    ' /proc/pressure/memory
  fi
}

read_load1() {
  if [[ -r /proc/loadavg ]]; then
    awk '{ print $1; exit }' /proc/loadavg
  fi
}

is_tight_ram_host() {
  local mem_total="${1:-}"
  [[ -n "${mem_total}" && "${mem_total}" =~ ^[0-9]+$ && "${mem_total}" -gt 0 && "${mem_total}" -le 16384 ]]
}

apply_go_runtime_env() {
  local nproc="$1"
  local mem_total="$2"

  local tight_host=false
  if is_tight_ram_host "${mem_total}"; then
    tight_host=true
  fi

  if [[ -z "${GOMAXPROCS:-}" ]]; then
    if [[ -n "${GO_TEST_GOMAXPROCS:-}" ]]; then
      if ! is_falsy "${GO_TEST_GOMAXPROCS}" && [[ "${GO_TEST_GOMAXPROCS}" =~ ^[0-9]+$ && "${GO_TEST_GOMAXPROCS}" -ge 1 ]]; then
        export GOMAXPROCS="${GO_TEST_GOMAXPROCS}"
      fi
    else
      export GOMAXPROCS="$(( nproc < 4 ? nproc : 4 ))"
    fi
  fi

  if [[ -z "${GOGC:-}" ]]; then
    if [[ -n "${GO_TEST_GOGC:-}" ]]; then
      if ! is_falsy "${GO_TEST_GOGC}"; then
        export GOGC="${GO_TEST_GOGC}"
      fi
    else
      export GOGC=50
    fi
  fi

  if [[ -z "${GOMEMLIMIT:-}" ]]; then
    if [[ -n "${GO_TEST_GOMEMLIMIT:-}" ]]; then
      if ! is_falsy "${GO_TEST_GOMEMLIMIT}"; then
        export GOMEMLIMIT="${GO_TEST_GOMEMLIMIT}"
      fi
    elif [[ "${tight_host}" == true ]]; then
      export GOMEMLIMIT="3072MiB"
    else
      export GOMEMLIMIT="4096MiB"
    fi
  fi
}

can_use_systemd_user_cgroup() {
  local uid_num="$1"
  if is_falsy "${GO_TEST_CGROUP:-1}"; then
    return 1
  fi
  if ! command -v systemd-run >/dev/null 2>&1; then
    return 1
  fi
  local runtime_dir="${XDG_RUNTIME_DIR:-}"
  if [[ -z "${runtime_dir}" && -S "/run/user/${uid_num}/bus" ]]; then
    export XDG_RUNTIME_DIR="/run/user/${uid_num}"
    runtime_dir="${XDG_RUNTIME_DIR}"
  fi
  if [[ -z "${runtime_dir}" || ! -S "${runtime_dir}/bus" ]]; then
    return 1
  fi
  local ctrl_file="/sys/fs/cgroup/user.slice/user-${uid_num}.slice/user@${uid_num}.service/cgroup.controllers"
  if [[ ! -r "${ctrl_file}" ]]; then
    return 1
  fi
  grep -qw "memory" "${ctrl_file}" 2>/dev/null
}

build_run_prefix() {
  local use_cgroup="${1:-false}"
  local mem_total="${2:-}"
  local uid_num="${3:-}"

  RUN_PREFIX=()
  if [[ "${use_cgroup}" == true ]] && can_use_systemd_user_cgroup "${uid_num}"; then
    local mem_high="${GO_TEST_CGROUP_MEM_HIGH:-}"
    local mem_max="${GO_TEST_CGROUP_MEM_MAX:-}"
    local swap_max="${GO_TEST_CGROUP_SWAP_MAX:-2G}"

    if [[ -z "${mem_high}" || -z "${mem_max}" ]]; then
      if [[ -n "${mem_total}" && "${mem_total}" =~ ^[0-9]+$ && "${mem_total}" -gt 0 ]]; then
        local calc_high=$(( mem_total * 50 / 100 ))
        local calc_max=$(( mem_total * 65 / 100 ))
        (( calc_high < 1024 )) && calc_high=1024
        (( calc_high > 16384 )) && calc_high=16384
        (( calc_max < 1536 )) && calc_max=1536
        (( calc_max > 24576 )) && calc_max=24576
        if (( calc_high >= calc_max )); then
          calc_high=$(( calc_max - 256 ))
        fi
        [[ -z "${mem_high}" ]] && mem_high="${calc_high}M"
        [[ -z "${mem_max}" ]] && mem_max="${calc_max}M"
      else
        [[ -z "${mem_high}" ]] && mem_high="4G"
        [[ -z "${mem_max}" ]] && mem_max="6G"
      fi
    fi

    RUN_PREFIX+=(systemd-run --user --scope --quiet --collect --same-dir)
    if systemd-run --help 2>/dev/null | grep -q -- '--expand-environment'; then
      RUN_PREFIX+=(--expand-environment=no)
    fi
    if [[ -n "${mem_high}" ]] && ! is_falsy "${mem_high}"; then
      RUN_PREFIX+=(-p "MemoryHigh=${mem_high}")
    fi
    if [[ -n "${mem_max}" ]] && ! is_falsy "${mem_max}"; then
      RUN_PREFIX+=(-p "MemoryMax=${mem_max}")
    fi
    if [[ -n "${swap_max}" ]] && ! is_falsy "${swap_max}"; then
      RUN_PREFIX+=(-p "MemorySwapMax=${swap_max}")
    fi
    RUN_PREFIX+=(--)
  fi

  if [[ "${GO_TEST_NICE:-10}" != "off" ]] && command -v nice >/dev/null 2>&1; then
    RUN_PREFIX+=(nice -n "${GO_TEST_NICE:-10}")
  fi
  if [[ "${GO_TEST_IONICE:-1}" != "0" ]] && command -v ionice >/dev/null 2>&1; then
    if ionice -c 2 -n 7 true 2>/dev/null; then
      RUN_PREFIX+=(ionice -c 2 -n 7)
    fi
  fi
}

NPROC="$(detect_nproc)"
MEM_TOTAL="$(read_mem_total_mb || true)"
UID_NUM="$(id -u)"
HELD_MODE="${NORAFLOW_GO_TEST_GUARD_HELD:-}"

if [[ -n "${HELD_MODE}" ]]; then
  apply_go_runtime_env "${NPROC}" "${MEM_TOTAL}"
  build_run_prefix false "${MEM_TOTAL}" "${UID_NUM}"
  exec "${RUN_PREFIX[@]}" "$@"
fi

WAIT_TIMEOUT="${GO_TEST_WAIT_TIMEOUT:-300}"
if [[ ! "${WAIT_TIMEOUT}" =~ ^[0-9]+$ ]]; then
  WAIT_TIMEOUT=300
fi
POLL_BASE="${GO_TEST_POLL_INTERVAL:-4}"
if [[ ! "${POLL_BASE}" =~ ^[0-9]+$ || "${POLL_BASE}" -lt 1 ]]; then
  POLL_BASE=4
fi

MIN_AVAIL_MB="${GO_TEST_MIN_AVAIL_MB:-2048}"
if [[ "${LOCK_MODE}" == "exclusive" ]]; then
  MIN_AVAIL_MB="${GO_TEST_MIN_AVAIL_MB_RACE:-4096}"
fi
MAX_PSI_SOME="${GO_TEST_MAX_MEM_PSI_SOME:-10.0}"
MAX_PSI_FULL="${GO_TEST_MAX_MEM_PSI_FULL:-2.0}"
MAX_LOAD_RATIO="${GO_TEST_MAX_LOAD_RATIO:-0.85}"

LOCK_FILE="${GO_TEST_LOCK_FILE:-/tmp/noraflow-go-test-${UID_NUM}.lock}"
mkdir -p "$(dirname "${LOCK_FILE}")"

OLD_UMASK="$(umask)"
umask 077
exec 9>>"${LOCK_FILE}"
umask "${OLD_UMASK}"

START_EPOCH="$(date +%s)"

if command -v flock >/dev/null 2>&1; then
  LOCK_FLAG="-x"
  if [[ "${LOCK_MODE}" == "shared" ]]; then
    LOCK_FLAG="-s"
  fi
  if ! flock -n "${LOCK_FLAG}" 9; then
    echo "[go-tool-guard] waiting for host go-test ${LOCK_MODE} lock (${LOCK_FILE}, timeout=${WAIT_TIMEOUT}s)..." >&2
    if ! flock "${LOCK_FLAG}" -w "${WAIT_TIMEOUT}" 9; then
      echo "[go-tool-guard] timed out after ${WAIT_TIMEOUT}s waiting for host go-test ${LOCK_MODE} lock" >&2
      exit 124
    fi
    LOCK_WAITED=$(( $(date +%s) - START_EPOCH ))
    echo "[go-tool-guard] acquired ${LOCK_MODE} lock after ${LOCK_WAITED}s" >&2
  fi
fi

while true; do
  MEM_AVAIL="$(read_mem_avail_mb || true)"
  PSI_LINE="$(read_mem_psi || true)"
  PSI_SOME=""
  PSI_FULL=""
  if [[ -n "${PSI_LINE}" ]]; then
    read -r PSI_SOME PSI_FULL <<< "${PSI_LINE}"
  fi
  LOAD1="$(read_load1 || true)"

  REASONS="$(awk \
    -v mem="${MEM_AVAIL}" -v min_mem="${MIN_AVAIL_MB}" \
    -v psi_s="${PSI_SOME}" -v max_psi_s="${MAX_PSI_SOME}" \
    -v psi_f="${PSI_FULL}" -v max_psi_f="${MAX_PSI_FULL}" \
    -v load1="${LOAD1}" -v nproc="${NPROC}" -v max_lr="${MAX_LOAD_RATIO}" \
    'BEGIN {
      r = ""
      if (mem != "" && (mem + 0) < (min_mem + 0)) {
        r = r (r != "" ? ", " : "") sprintf("MemAvail=%dMiB<%dMiB", mem+0, min_mem+0)
      }
      if (psi_s != "" && (psi_s + 0) >= (max_psi_s + 0)) {
        r = r (r != "" ? ", " : "") sprintf("memPSI_some=%.2f%%>=%.1f%%", psi_s+0, max_psi_s+0)
      }
      if (psi_f != "" && (psi_f + 0) >= (max_psi_f + 0)) {
        r = r (r != "" ? ", " : "") sprintf("memPSI_full=%.2f%%>=%.1f%%", psi_f+0, max_psi_f+0)
      }
      if (load1 != "" && nproc > 0) {
        max_load = (nproc + 0) * (max_lr + 0)
        if ((load1 + 0) > max_load) {
          r = r (r != "" ? ", " : "") sprintf("load1=%.2f>%.2f", load1+0, max_load)
        }
      }
      print r
    }')"

  if [[ -z "${REASONS}" ]]; then
    break
  fi

  NOW_EPOCH="$(date +%s)"
  ELAPSED=$(( NOW_EPOCH - START_EPOCH ))
  if (( ELAPSED >= WAIT_TIMEOUT )); then
    echo "[go-tool-guard] timed out after ${ELAPSED}s waiting for host resources: ${REASONS}" >&2
    exit 124
  fi

  REMAINING=$(( WAIT_TIMEOUT - ELAPSED ))
  JITTER=$(( (RANDOM % 3) - 1 ))
  SLEEP_SECS=$(( POLL_BASE + JITTER ))
  (( SLEEP_SECS < 1 )) && SLEEP_SECS=1
  (( SLEEP_SECS > REMAINING )) && SLEEP_SECS="${REMAINING}"

  echo "[go-tool-guard] host busy, deferring $1 (${LOCK_MODE}): ${REASONS} (elapsed ${ELAPSED}s/${WAIT_TIMEOUT}s, retry in ${SLEEP_SECS}s)" >&2
  sleep "${SLEEP_SECS}"
done

apply_go_runtime_env "${NPROC}" "${MEM_TOTAL}"
build_run_prefix true "${MEM_TOTAL}" "${UID_NUM}"

set +e
NORAFLOW_GO_TEST_GUARD_HELD="${LOCK_MODE}" "${RUN_PREFIX[@]}" "$@" 9>&-
RC=$?
set -e
exit "${RC}"
