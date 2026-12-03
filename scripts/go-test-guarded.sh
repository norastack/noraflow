#!/usr/bin/env bash
# Resource-aware cross-session wrapper for `go test`.
# Prevents concurrent `-race` / full-suite `go test` stampedes and swap thrashing
# across multiple parallel AI/developer sessions on shared dev hosts.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: go-test-guarded [go test flags and packages...]

Cross-session resource-aware wrapper for `go test`.
Shares the POSIX flock file with `invar verify` so shell commands, Makefiles,
and Invar MCP/CLI verifiers coordinate on the same host slot.

Environment variables:
  GO_BIN / GO                 Explicit `go` binary path
  GO_TEST_GUARD               Set to 0/false/off/no to bypass guard
  GO_TEST_GUARD_MODE          Force lock mode: exclusive | shared
  GO_TEST_LOCK_FILE           Shared flock path (default: /tmp/noraflow-go-test-<uid>.lock)
  GO_TEST_MIN_AVAIL_MB_RACE   Min MemAvailable MiB for -race (default: 4096)
  GO_TEST_MIN_AVAIL_MB        Min MemAvailable MiB for non-race (default: 2048)
  GO_TEST_MAX_MEM_PSI_SOME    Max /proc/pressure/memory some avg10 % (default: 10.0)
  GO_TEST_MAX_MEM_PSI_FULL    Max /proc/pressure/memory full avg10 % (default: 2.0)
  GO_TEST_MAX_LOAD_RATIO      Max load1 / nproc ratio (default: 0.85)
  GO_TEST_WAIT_TIMEOUT        Max seconds waiting for lock/resources (default: 300)
  GO_TEST_POLL_INTERVAL       Base polling seconds while waiting (default: 4)
  GO_TEST_P                   Explicit default `-p` when caller omits `-p`
  GO_TEST_NICE                nice increment or `off` (default: 10)
  GO_TEST_IONICE              Set to 0 to skip ionice best-effort priority (default: 1)
EOF
}

if [[ "${1:-}" == "--guard-help" ]]; then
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

resolve_go_bin() {
  local cand=""
  for cand in "${GO_BIN:-}" "${GO:-}"; do
    if [[ -n "${cand}" && -x "${cand}" ]]; then
      printf '%s\n' "${cand}"
      return 0
    fi
  done
  if command -v go >/dev/null 2>&1; then
    command -v go
    return 0
  fi
  for cand in \
    "${GOROOT:+${GOROOT}/bin/go}" \
    "${HOME}/.g/go/bin/go" \
    "${HOME}/.asdf/shims/go" \
    "${HOME}/.local/share/mise/shims/go" \
    "${HOME}/sdk/go/bin/go" \
    "/usr/local/go/bin/go" \
    "/opt/homebrew/bin/go"; do
    if [[ -n "${cand}" && -x "${cand}" ]]; then
      printf '%s\n' "${cand}"
      return 0
    fi
  done
  echo "[go-test-guard] error: 'go' binary not found in PATH or standard Go locations" >&2
  return 127
}

GO_RESOLVED="$(resolve_go_bin)"
GO_DIR="$(dirname "${GO_RESOLVED}")"
case ":${PATH}:" in
  *":${GO_DIR}:"*) ;;
  *) export PATH="${GO_DIR}:${PATH}" ;;
esac

# Infer GOPATH when unset inside <gopath>/src/... (matching Makefile/Invar behavior)
if [[ -z "${GOPATH:-}" && -z "${GOMODCACHE:-}" && "${PWD}/" == */src/* ]]; then
  INFERRED_GOPATH="${PWD%%/src/*}"
  if [[ -d "${INFERRED_GOPATH}/pkg/mod" ]]; then
    export GOPATH="${INFERRED_GOPATH}"
  fi
fi

# Direct pass-through on CI or explicit opt-out
if is_truthy "${CI:-}" || is_falsy "${GO_TEST_GUARD:-1}"; then
  exec "${GO_RESOLVED}" test "$@"
fi

# Inspect caller arguments (stop before -args / --)
IS_RACE=false
IS_REPO_WIDE=false
HAS_P_FLAG=false
IS_HELP=false
EXPECT_FLAG_VAL=false

for arg in "$@"; do
  if [[ "${EXPECT_FLAG_VAL}" == true ]]; then
    EXPECT_FLAG_VAL=false
    continue
  fi
  case "${arg}" in
    --|-args)
      break
      ;;
    -h|-help|--help)
      IS_HELP=true
      break
      ;;
    -race|--race|-race=true|--race=true|-race=1|--race=1)
      IS_RACE=true
      ;;
    -p|--p)
      HAS_P_FLAG=true
      EXPECT_FLAG_VAL=true
      ;;
    -p=*|--p=*)
      HAS_P_FLAG=true
      ;;
    -bench|-benchtime|-blockprofile|-blockprofilerate|-buildmode|-buildvcs|-compiler|-count|-covermode|-coverpkg|-coverprofile|-cpu|-cpuprofile|-exec|-fuzz|-fuzzminimizetime|-fuzztime|-gcflags|-gocachehash|-installsuffix|-ldflags|-list|-memprofile|-memprofilerate|-mod|-modfile|-mutexprofile|-mutexprofilefraction|-o|-outputdir|-overlay|-parallel|-pgo|-pkgdir|-run|-shuffle|-skip|-tags|-timeout|-toolexec|-trace|-vet)
      EXPECT_FLAG_VAL=true
      ;;
    -*)
      ;;
    ./...|...)
      IS_REPO_WIDE=true
      ;;
  esac
done

if [[ "${IS_HELP}" == true ]]; then
  exec "${GO_RESOLVED}" test "$@"
fi

LOCK_MODE="shared"
if [[ "${IS_RACE}" == true || "${IS_REPO_WIDE}" == true ]]; then
  LOCK_MODE="exclusive"
fi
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

read_mem_avail_mb() {
  if [[ -r /proc/meminfo ]]; then
    awk '/^MemAvailable:/ { print int($2 / 1024); exit }' /proc/meminfo
  fi
}

read_mem_psi() {
  # Prints "some_avg10 full_avg10" or empty if PSI unavailable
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

compute_target_p() {
  local nproc="$1"
  local mem_avail="$2"
  local is_race="$3"
  local nested_upgrade="${4:-false}"

  if [[ -n "${GO_TEST_P:-}" && "${GO_TEST_P}" =~ ^[0-9]+$ && "${GO_TEST_P}" -ge 1 ]]; then
    printf '%s\n' "${GO_TEST_P}"
    return 0
  fi

  local p
  if [[ "${is_race}" == true ]]; then
    p=$(( nproc / 4 ))
    (( p < 1 )) && p=1
    (( p > 4 )) && p=4
    if [[ -n "${mem_avail}" && "${mem_avail}" =~ ^[0-9]+$ && "${mem_avail}" -lt 6144 && "${p}" -gt 2 ]]; then
      p=2
    fi
    if [[ "${nested_upgrade}" == true && "${p}" -gt 2 ]]; then
      p=2
    fi
  else
    p=$(( nproc / 2 ))
    (( p < 2 )) && p=2
    (( p > 8 )) && p=8
    if [[ -n "${mem_avail}" && "${mem_avail}" =~ ^[0-9]+$ && "${mem_avail}" -lt 4096 && "${p}" -gt 4 ]]; then
      p=4
    fi
  fi
  printf '%s\n' "${p}"
}

build_run_prefix() {
  RUN_PREFIX=()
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
HELD_MODE="${NORAFLOW_GO_TEST_GUARD_HELD:-}"

# Prevent nested self-deadlock when tests spawn inner `go test` subprocesses.
if [[ -n "${HELD_MODE}" ]]; then
  NESTED_UPGRADE=false
  if [[ "${HELD_MODE}" == "shared" && "${LOCK_MODE}" == "exclusive" ]]; then
    NESTED_UPGRADE=true
    echo "[go-test-guard] nested -race inside shared guard: skipping re-lock to avoid deadlock (capping -p)" >&2
  fi
  MEM_AVAIL="$(read_mem_avail_mb || true)"
  FINAL_ARGS=()
  if [[ "${HAS_P_FLAG}" == false ]]; then
    TARGET_P="$(compute_target_p "${NPROC}" "${MEM_AVAIL}" "${IS_RACE}" "${NESTED_UPGRADE}")"
    FINAL_ARGS+=(-p "${TARGET_P}")
  fi
  FINAL_ARGS+=("$@")
  build_run_prefix
  exec "${RUN_PREFIX[@]}" "${GO_RESOLVED}" test "${FINAL_ARGS[@]}"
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
if [[ "${IS_RACE}" == true ]]; then
  MIN_AVAIL_MB="${GO_TEST_MIN_AVAIL_MB_RACE:-4096}"
fi
MAX_PSI_SOME="${GO_TEST_MAX_MEM_PSI_SOME:-10.0}"
MAX_PSI_FULL="${GO_TEST_MAX_MEM_PSI_FULL:-2.0}"
MAX_LOAD_RATIO="${GO_TEST_MAX_LOAD_RATIO:-0.85}"

UID_NUM="$(id -u)"
LOCK_FILE="${GO_TEST_LOCK_FILE:-/tmp/noraflow-go-test-${UID_NUM}.lock}"
mkdir -p "$(dirname "${LOCK_FILE}")"

# Open lock file on fd 9 with user-private permissions
OLD_UMASK="$(umask)"
umask 077
exec 9>>"${LOCK_FILE}"
umask "${OLD_UMASK}"

START_EPOCH="$(date +%s)"

if command -v flock >/dev/null 2>&1; then
  LOCK_FLAG="-s"
  if [[ "${LOCK_MODE}" == "exclusive" ]]; then
    LOCK_FLAG="-x"
  fi
  if ! flock -n "${LOCK_FLAG}" 9; then
    echo "[go-test-guard] waiting for host go-test ${LOCK_MODE} lock (${LOCK_FILE}, timeout=${WAIT_TIMEOUT}s)..." >&2
    if ! flock "${LOCK_FLAG}" -w "${WAIT_TIMEOUT}" 9; then
      echo "[go-test-guard] timed out after ${WAIT_TIMEOUT}s waiting for host go-test ${LOCK_MODE} lock" >&2
      exit 124
    fi
    LOCK_WAITED=$(( $(date +%s) - START_EPOCH ))
    echo "[go-test-guard] acquired ${LOCK_MODE} lock after ${LOCK_WAITED}s" >&2
  fi
fi

# Resource health gate (checked while holding lock to avoid TOCTOU stampedes)
LAST_MEM_AVAIL=""
while true; do
  MEM_AVAIL="$(read_mem_avail_mb || true)"
  LAST_MEM_AVAIL="${MEM_AVAIL}"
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
    echo "[go-test-guard] timed out after ${ELAPSED}s waiting for host resources: ${REASONS}" >&2
    exit 124
  fi

  REMAINING=$(( WAIT_TIMEOUT - ELAPSED ))
  JITTER=$(( (RANDOM % 3) - 1 ))
  SLEEP_SECS=$(( POLL_BASE + JITTER ))
  (( SLEEP_SECS < 1 )) && SLEEP_SECS=1
  (( SLEEP_SECS > REMAINING )) && SLEEP_SECS="${REMAINING}"

  echo "[go-test-guard] host busy, deferring go test (${LOCK_MODE}): ${REASONS} (elapsed ${ELAPSED}s/${WAIT_TIMEOUT}s, retry in ${SLEEP_SECS}s)" >&2
  sleep "${SLEEP_SECS}"
done

FINAL_ARGS=()
if [[ "${HAS_P_FLAG}" == false ]]; then
  TARGET_P="$(compute_target_p "${NPROC}" "${LAST_MEM_AVAIL}" "${IS_RACE}" false)"
  FINAL_ARGS+=(-p "${TARGET_P}")
fi
FINAL_ARGS+=("$@")

build_run_prefix

# Keep fd 9 open in this wrapper (holding flock until `go test` exits),
# while closing fd 9 in the child process (`9>&-`) so leaked subprocesses never hold the lock.
set +e
NORAFLOW_GO_TEST_GUARD_HELD="${LOCK_MODE}" "${RUN_PREFIX[@]}" "${GO_RESOLVED}" test "${FINAL_ARGS[@]}" 9>&-
RC=$?
set -e
exit "${RC}"
