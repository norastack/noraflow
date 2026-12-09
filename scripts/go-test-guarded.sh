#!/usr/bin/env bash
# Resource-aware cross-session wrapper for `go test`.
# Prevents concurrent `-race` / full-suite `go test` stampedes, unbounded runtime memory
# growth, and swap thrashing across parallel AI/developer sessions on shared dev hosts.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: go-test-guarded [go test flags and packages...]

Cross-session resource-aware wrapper for `go test`.
Shares the POSIX flock file with `go-tool-guarded` and `invar verify` so shell commands,
Makefiles, and Invar MCP/CLI verifiers coordinate on the same host slot, while bounding
runtime concurrency, Go heap growth, and process-tree memory/swap via systemd user cgroups.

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
  GO_TEST_PARALLEL            Explicit default `-parallel` (or `off` to skip injection)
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
HAS_PARALLEL_FLAG=false
IS_HELP=false
EXPECT_FLAG_VAL=false
PKG_COUNT=0
ELLIPSIS_COUNT=0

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
    -parallel|--parallel)
      HAS_PARALLEL_FLAG=true
      EXPECT_FLAG_VAL=true
      ;;
    -parallel=*|--parallel=*)
      HAS_PARALLEL_FLAG=true
      ;;
    -bench|-benchtime|-blockprofile|-blockprofilerate|-buildmode|-buildvcs|-compiler|-count|-covermode|-coverpkg|-coverprofile|-cpu|-cpuprofile|-exec|-fuzz|-fuzzminimizetime|-fuzztime|-gcflags|-gocachehash|-installsuffix|-ldflags|-list|-memprofile|-memprofilerate|-mod|-modfile|-mutexprofile|-mutexprofilefraction|-o|-outputdir|-overlay|-pgo|-pkgdir|-run|-shuffle|-skip|-tags|-timeout|-toolexec|-trace|-vet)
      EXPECT_FLAG_VAL=true
      ;;
    -*)
      ;;
    ./...|...)
      IS_REPO_WIDE=true
      PKG_COUNT=$((PKG_COUNT + 1))
      ELLIPSIS_COUNT=$((ELLIPSIS_COUNT + 1))
      ;;
    *)
      PKG_COUNT=$((PKG_COUNT + 1))
      if [[ "${arg}" == *"..."* ]]; then
        ELLIPSIS_COUNT=$((ELLIPSIS_COUNT + 1))
      fi
      ;;
  esac
done

if (( ELLIPSIS_COUNT >= 2 || PKG_COUNT >= 10 )); then
  IS_REPO_WIDE=true
fi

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

is_tight_ram_host() {
  local mem_total="${1:-}"
  [[ -n "${mem_total}" && "${mem_total}" =~ ^[0-9]+$ && "${mem_total}" -gt 0 && "${mem_total}" -le 16384 ]]
}

compute_target_p() {
  local nproc="$1"
  local mem_total="$2"
  local mem_avail="$3"
  local is_race="$4"
  local is_repo_wide="$5"
  local nested_upgrade="${6:-false}"

  if [[ -n "${GO_TEST_P:-}" && "${GO_TEST_P}" =~ ^[0-9]+$ && "${GO_TEST_P}" -ge 1 ]]; then
    printf '%s\n' "${GO_TEST_P}"
    return 0
  fi

  local tight_host=false
  if is_tight_ram_host "${mem_total}"; then
    tight_host=true
  fi

  local p
  if [[ "${is_race}" == true ]]; then
    p=$(( nproc / 4 ))
    (( p < 1 )) && p=1
    (( p > 4 )) && p=4
    if [[ "${is_repo_wide}" == true ]]; then
      if [[ "${tight_host}" == true ]] || [[ -n "${mem_avail}" && "${mem_avail}" =~ ^[0-9]+$ && "${mem_avail}" -lt 12288 ]]; then
        p=1
      elif (( p > 2 )); then
        p=2
      fi
    else
      if [[ "${tight_host}" == true || ( -n "${mem_avail}" && "${mem_avail}" =~ ^[0-9]+$ && "${mem_avail}" -lt 6144 ) ]]; then
        (( p > 2 )) && p=2
      fi
      if [[ -n "${mem_avail}" && "${mem_avail}" =~ ^[0-9]+$ && "${mem_avail}" -lt 4608 ]]; then
        p=1
      fi
    fi
    if [[ "${nested_upgrade}" == true && "${p}" -gt 2 ]]; then
      p=2
    fi
  else
    p=$(( nproc / 2 ))
    (( p < 2 )) && p=2
    (( p > 8 )) && p=8
    if [[ "${tight_host}" == true || ( -n "${mem_avail}" && "${mem_avail}" =~ ^[0-9]+$ && "${mem_avail}" -lt 4096 ) ]]; then
      (( p > 4 )) && p=4
    fi
    if [[ "${is_repo_wide}" == true ]]; then
      if [[ "${tight_host}" == true && "${p}" -gt 3 ]]; then
        p=3
      fi
      if [[ -n "${mem_avail}" && "${mem_avail}" =~ ^[0-9]+$ && "${mem_avail}" -lt 4096 && "${p}" -gt 2 ]]; then
        p=2
      fi
    fi
  fi
  printf '%s\n' "${p}"
}

compute_target_parallel() {
  local mem_total="$1"
  local mem_avail="$2"
  local is_race="$3"
  local is_repo_wide="$4"

  if [[ -n "${GO_TEST_PARALLEL:-}" ]]; then
    if is_falsy "${GO_TEST_PARALLEL}"; then
      return 0
    fi
    if [[ "${GO_TEST_PARALLEL}" =~ ^[0-9]+$ && "${GO_TEST_PARALLEL}" -ge 1 ]]; then
      printf '%s\n' "${GO_TEST_PARALLEL}"
      return 0
    fi
  fi

  local tight_host=false
  if is_tight_ram_host "${mem_total}"; then
    tight_host=true
  fi

  if [[ "${is_race}" == true ]]; then
    if [[ "${is_repo_wide}" == true || "${tight_host}" == true ]] || [[ -n "${mem_avail}" && "${mem_avail}" =~ ^[0-9]+$ && "${mem_avail}" -lt 8192 ]]; then
      printf '2\n'
    else
      printf '4\n'
    fi
    return 0
  fi

  if [[ "${is_repo_wide}" == true || "${tight_host}" == true ]]; then
    printf '4\n'
  fi
}

apply_go_runtime_env() {
  local nproc="$1"
  local mem_total="$2"
  local target_p="$3"
  local is_race="$4"
  local is_repo_wide="$5"

  local tight_host=false
  if is_tight_ram_host "${mem_total}"; then
    tight_host=true
  fi

  # 1. GOMAXPROCS: caps Go compiler backend goroutines and per-binary test scheduler threads
  if [[ -z "${GOMAXPROCS:-}" ]]; then
    if [[ -n "${GO_TEST_GOMAXPROCS:-}" ]]; then
      if ! is_falsy "${GO_TEST_GOMAXPROCS}" && [[ "${GO_TEST_GOMAXPROCS}" =~ ^[0-9]+$ && "${GO_TEST_GOMAXPROCS}" -ge 1 ]]; then
        export GOMAXPROCS="${GO_TEST_GOMAXPROCS}"
      fi
    else
      local mp=""
      if [[ "${is_race}" == true ]] || [[ "${is_repo_wide}" == true && "${tight_host}" == true ]]; then
        mp=$(( nproc < 4 ? nproc : 4 ))
      elif [[ "${tight_host}" == true ]]; then
        mp=$(( nproc < 6 ? nproc : 6 ))
      fi
      if [[ -n "${mp}" && "${mp}" -ge 1 ]]; then
        export GOMAXPROCS="${mp}"
      fi
    fi
  fi

  # 2. GOGC: tighter heap target under -race or repo-wide builds/tests
  if [[ -z "${GOGC:-}" ]]; then
    if [[ -n "${GO_TEST_GOGC:-}" ]]; then
      if ! is_falsy "${GO_TEST_GOGC}"; then
        export GOGC="${GO_TEST_GOGC}"
      fi
    elif [[ "${is_race}" == true || "${is_repo_wide}" == true ]]; then
      export GOGC=50
    fi
  fi

  # 3. GOMEMLIMIT: soft per-process Go heap ceiling (complements cgroup process-tree hard limit)
  if [[ -z "${GOMEMLIMIT:-}" ]]; then
    if [[ -n "${GO_TEST_GOMEMLIMIT:-}" ]]; then
      if ! is_falsy "${GO_TEST_GOMEMLIMIT}"; then
        export GOMEMLIMIT="${GO_TEST_GOMEMLIMIT}"
      fi
    else
      local mem_limit=""
      if [[ "${tight_host}" == true ]]; then
        if [[ -n "${target_p}" && "${target_p}" =~ ^[0-9]+$ && "${target_p}" -le 1 ]]; then
          mem_limit="3072MiB"
        else
          mem_limit="2048MiB"
        fi
      elif [[ "${is_race}" == true || "${is_repo_wide}" == true ]]; then
        mem_limit="4096MiB"
      fi
      if [[ -n "${mem_limit}" ]]; then
        export GOMEMLIMIT="${mem_limit}"
      fi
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

# Prevent nested self-deadlock when tests spawn inner `go test` subprocesses.
# Outer scope already provides cgroup containment, so inner run skips re-wrapping.
if [[ -n "${HELD_MODE}" ]]; then
  NESTED_UPGRADE=false
  if [[ "${HELD_MODE}" == "shared" && "${LOCK_MODE}" == "exclusive" ]]; then
    NESTED_UPGRADE=true
    echo "[go-test-guard] nested -race inside shared guard: skipping re-lock to avoid deadlock (capping -p)" >&2
  fi
  MEM_AVAIL="$(read_mem_avail_mb || true)"
  TARGET_P="$(compute_target_p "${NPROC}" "${MEM_TOTAL}" "${MEM_AVAIL}" "${IS_RACE}" "${IS_REPO_WIDE}" "${NESTED_UPGRADE}")"
  FINAL_ARGS=()
  if [[ "${HAS_P_FLAG}" == false ]]; then
    FINAL_ARGS+=(-p "${TARGET_P}")
  fi
  if [[ "${HAS_PARALLEL_FLAG}" == false ]]; then
    TARGET_PARALLEL="$(compute_target_parallel "${MEM_TOTAL}" "${MEM_AVAIL}" "${IS_RACE}" "${IS_REPO_WIDE}")"
    if [[ -n "${TARGET_PARALLEL}" ]]; then
      FINAL_ARGS+=(-parallel "${TARGET_PARALLEL}")
    fi
  fi
  FINAL_ARGS+=("$@")
  apply_go_runtime_env "${NPROC}" "${MEM_TOTAL}" "${TARGET_P}" "${IS_RACE}" "${IS_REPO_WIDE}"
  build_run_prefix false "${MEM_TOTAL}" "${UID_NUM}"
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

TARGET_P="$(compute_target_p "${NPROC}" "${MEM_TOTAL}" "${LAST_MEM_AVAIL}" "${IS_RACE}" "${IS_REPO_WIDE}" false)"
FINAL_ARGS=()
if [[ "${HAS_P_FLAG}" == false ]]; then
  FINAL_ARGS+=(-p "${TARGET_P}")
fi
if [[ "${HAS_PARALLEL_FLAG}" == false ]]; then
  TARGET_PARALLEL="$(compute_target_parallel "${MEM_TOTAL}" "${LAST_MEM_AVAIL}" "${IS_RACE}" "${IS_REPO_WIDE}")"
  if [[ -n "${TARGET_PARALLEL}" ]]; then
    FINAL_ARGS+=(-parallel "${TARGET_PARALLEL}")
  fi
fi
FINAL_ARGS+=("$@")

apply_go_runtime_env "${NPROC}" "${MEM_TOTAL}" "${TARGET_P}" "${IS_RACE}" "${IS_REPO_WIDE}"
build_run_prefix true "${MEM_TOTAL}" "${UID_NUM}"

# Keep fd 9 open in this wrapper (holding flock until `go test` exits),
# while closing fd 9 in the child process (`9>&-`) so leaked subprocesses never hold the lock.
set +e
NORAFLOW_GO_TEST_GUARD_HELD="${LOCK_MODE}" "${RUN_PREFIX[@]}" "${GO_RESOLVED}" test "${FINAL_ARGS[@]}" 9>&-
RC=$?
set -e
exit "${RC}"
