#!/usr/bin/env bash
# Run the LoLa (Google Benchmark) and iceoryx2 API benchmarks and write raw results to
# results/<target>/<run_id>/ (or $OUT). Works on this machine or on a target board.
#
#   LoLa:     each binary with --benchmark_out=<name>.json --benchmark_out_format=json
#             (console table kept in <name>.log), pinned to $CPU_CORE
#   iceoryx2: benchmark-publish-subscribe-api --bench-all at each payload, $IOX_REPEATS times,
#             pinned with --cpu-core $CPU_CORE -> iox2_api_p<payload>_r<n>.log
#   meta.json: run id, timestamp, target (name, kind, host info), source revisions, settings
#
# Where the benchmarks run (TARGET):
#   (unset)              this machine (default)
#   user@host            a board over ssh/scp: binaries are copied to $REMOTE_DIR, run there
#                        pinned with $PIN_CMD, results copied back
#   adb[:serial]         an Android/Linux board over adb push/shell/pull
#   qemu-aarch64         this machine, aarch64 binaries under qemu-aarch64 user mode with
#                        sysroot $QEMU_SYSROOT and extra libraries $QEMU_LIB_PATH
#                        (smoke test only: timings are emulated)
#
# The LoLa binaries load score/mw/com/performance_benchmarks/api_microbenchmarks/config/*.json
# relative to their working folder: locally they start in $LOLA_CWD (default $COMM_WT), on a
# board in $REMOTE_DIR, where $LOLA_CONFIG_DIR is copied first.
#
# Environment (all optional):
#   TARGET_NAME   name used for results/ and baseline/ folders and in meta.json
#                 (default: wsl2-x86_64 / <host part of TARGET> / qemu-aarch64)
#   LOLA_BIN_DIR  folder with the LoLa benchmark binaries
#                 (default $COMM_WT/bazel-bin/score/mw/com/performance_benchmarks/api_microbenchmarks)
#   IOX_BIN       iceoryx2 benchmark binary (default $IOX_WT/target/release/benchmark-publish-subscribe-api)
#   COMM_WT / IOX_WT  worktrees (default ~/score/communication-pr / ~/score/iceoryx2-pr)
#   BUILD=1       build missing binaries first; BUILD_CONFIG adds a Bazel config (e.g. linux_arm64_gcc_12)
#                 and CARGO_TARGET a Rust target triple (e.g. aarch64-unknown-linux-gnu)
#   CPU_CORE      core to pin to (default 2)
#   PIN_CMD       pin command on the target, {core} is replaced (default "taskset -c {core}";
#                 QNX: "on -C {core}")
#   REMOTE_DIR    working folder on the board (default /tmp/sdv-bench)
#   REMOTE_ENV    environment for the binaries on a board, e.g. "LD_LIBRARY_PATH=/tmp/sdv-bench/lib"
#   SSH_OPTS      extra ssh/scp options
#   LOLA_BENCHMARKS  binary names (default: all six)  LOLA_ARGS  extra Google Benchmark flags
#   IOX_PAYLOADS  (default "64 4096 5242880")   IOX_REPEATS (default 5)   IOX_ITERS (default 1000000)
#   COMM_REV / IOX_REV  version names for meta.json when the binaries have no worktree here
#   SKIP_LOLA=1 / SKIP_ICEORYX=1   MAX_LOAD (default 2)   RUN_ID   OUT
#   DRY_RUN=1     print the commands instead of running them (used by the self-tests)
set -euo pipefail
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY

HERE="$(cd "$(dirname "$0")" && pwd)"
CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"   # config.toml; the environment wins
TARGET="${TARGET:-}"
COMM_WT="${COMM_WT:-$HOME/score/communication-pr}"
IOX_WT="${IOX_WT:-$HOME/score/iceoryx2-pr}"
LOLA_PKG=score/mw/com/performance_benchmarks/api_microbenchmarks
LOLA_BIN_DIR="${LOLA_BIN_DIR:-$COMM_WT/bazel-bin/$LOLA_PKG}"
IOX_BIN="${IOX_BIN:-$IOX_WT/target/${CARGO_TARGET:+$CARGO_TARGET/}release/benchmark-publish-subscribe-api}"
CPU_CORE="${CPU_CORE:-2}"
DEFAULT_PIN="taskset -c {core}"
PIN_CMD="${PIN_CMD:-$DEFAULT_PIN}"
PIN="$(printf "%s" "$PIN_CMD" | sed "s/{core}/$CPU_CORE/g")"
REMOTE_DIR="${REMOTE_DIR:-/tmp/sdv-bench}"
REMOTE_ENV="${REMOTE_ENV:-}"
SSH_OPTS="${SSH_OPTS:-}"
QEMU="${QEMU:-qemu-aarch64-static}"
QEMU_SYSROOT="${QEMU_SYSROOT:-}"
QEMU_LIB_PATH="${QEMU_LIB_PATH:-}"
LOLA_CONFIG_DIR="${LOLA_CONFIG_DIR:-$COMM_WT/$LOLA_PKG/config}"
LOLA_CWD="${LOLA_CWD:-$COMM_WT}"
LOLA_BENCHMARKS="${LOLA_BENCHMARKS:-lola_set_receive_handler_benchmark lola_event_latency_benchmark lola_method_call_benchmark lola_allocate_send_benchmark lola_get_new_samples_benchmark lola_get_num_new_samples_available_benchmark}"
LOLA_ARGS="${LOLA_ARGS:-}"
IOX_PAYLOADS="${IOX_PAYLOADS:-64 4096 5242880}"
IOX_REPEATS="${IOX_REPEATS:-5}"
IOX_ITERS="${IOX_ITERS:-1000000}"
MAX_LOAD="${MAX_LOAD:-2}"
DRY_RUN="${DRY_RUN:-0}"

case "$TARGET" in
    "")            KIND=local;  DEFAULT_NAME="$(grep -qi microsoft /proc/sys/kernel/osrelease 2>/dev/null && echo wsl2 || echo linux)-$(uname -m)" ;;
    qemu-aarch64)  KIND=qemu;   DEFAULT_NAME=qemu-aarch64 ;;
    adb|adb:*)     KIND=adb;    DEFAULT_NAME="adb-${TARGET#adb:}"; DEFAULT_NAME="${DEFAULT_NAME%-adb}" ;;
    *@*|*)         KIND=ssh;    DEFAULT_NAME="${TARGET#*@}" ;;
esac
TARGET_NAME="${TARGET_NAME:-$DEFAULT_NAME}"
RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
OUT="${OUT:-$HERE/results/$TARGET_NAME/$RUN_ID}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"   # absolute: the benchmarks start in another folder
ADB=(adb); [ "$KIND" = adb ] && [ "$TARGET" != adb ] && ADB=(adb -s "${TARGET#adb:}")

say() { echo "$*"; }
run() { if [ "$DRY_RUN" = 1 ]; then echo "+ $*"; else "$@"; fi; }

# --- target primitives -------------------------------------------------------------------
t_shell() {  # command string, run on the target; stdout/stderr pass through
    case "$KIND" in
        local|qemu) run bash -c "$1" ;;
        ssh)        run ssh $SSH_OPTS "$TARGET" "$1" ;;
        adb)        run "${ADB[@]}" shell "$1" ;;
    esac
}
t_push() {  # local_file -> $REMOTE_DIR/
    case "$KIND" in
        ssh) run scp -q $SSH_OPTS "$1" "$TARGET:$REMOTE_DIR/" ;;
        adb) run "${ADB[@]}" push "$1" "$REMOTE_DIR/" ;;
    esac
}
t_pull() {  # remote_file local_dir
    case "$KIND" in
        ssh) run scp -q $SSH_OPTS "$TARGET:$1" "$2/" ;;
        adb) run "${ADB[@]}" pull "$1" "$2/" ;;
    esac
}
# exe_path args...: how to start a binary on the target, pinned to $CPU_CORE
t_cmd() {
    local exe="$1"; shift
    case "$KIND" in
        local) echo "cd $LOLA_CWD && $PIN $exe $*" ;;
        qemu)  local q="$QEMU"
               [ -n "$QEMU_SYSROOT" ] && q="$q -L $QEMU_SYSROOT"
               [ -n "$QEMU_LIB_PATH" ] && q="$q -E LD_LIBRARY_PATH=$QEMU_LIB_PATH"
               echo "cd $LOLA_CWD && $PIN $q $exe $*" ;;
        ssh|adb) echo "cd $REMOTE_DIR && ${REMOTE_ENV:+env $REMOTE_ENV }$PIN ./$(basename "$exe") $*" ;;
    esac
}
# The LoLa benchmarks read their mw::com config from the RELATIVE path
# $LOLA_PKG/config/*.json, so they start in a folder that contains it: the communication
# worktree locally, $REMOTE_DIR on a board (the config folder is copied there).
t_push_config() {
    case "$KIND" in
        ssh) t_shell "mkdir -p $REMOTE_DIR/$LOLA_PKG"; run scp -q -r $SSH_OPTS "$LOLA_CONFIG_DIR" "$TARGET:$REMOTE_DIR/$LOLA_PKG/" ;;
        adb) t_shell "mkdir -p $REMOTE_DIR/$LOLA_PKG"; run "${ADB[@]}" push "$LOLA_CONFIG_DIR" "$REMOTE_DIR/$LOLA_PKG/" ;;
    esac
}
# path where an output file is written on the target
t_out() { case "$KIND" in local|qemu) echo "$OUT/$1" ;; *) echo "$REMOTE_DIR/$1" ;; esac; }

# --- preflight ---------------------------------------------------------------------------
if [ "$KIND" = ssh ] || [ "$KIND" = adb ]; then
    t_shell "mkdir -p $REMOTE_DIR"
fi
if [ "$DRY_RUN" != 1 ]; then
    load1="$(t_shell 'cut -d" " -f1 /proc/loadavg' 2>/dev/null || echo 0)"
    if awk -v l="$load1" -v m="$MAX_LOAD" 'BEGIN{exit !(l>m)}'; then
        say "WARNING: load average on the target is $load1 (> $MAX_LOAD). Results will be noisy."
    fi
fi

rev() { (cd "$1" 2>/dev/null && git describe --tags --always 2>/dev/null) || echo unknown; }
if [ "$KIND" = local ] || [ "$DRY_RUN" = 1 ]; then
    T_UNAME="$(uname -srm)"; T_CPU="$(grep -m1 'model name' /proc/cpuinfo 2>/dev/null | cut -d: -f2- | sed 's/^ //')"
    T_NPROC="$(nproc)"; T_LOAD="$(cut -d' ' -f1-3 /proc/loadavg)"
else
    T_UNAME="$(t_shell 'uname -srm' 2>/dev/null || echo unknown)"
    T_CPU="$(t_shell "grep -m1 -iE 'model name|Hardware|cpu model' /proc/cpuinfo | cut -d: -f2-" 2>/dev/null | sed 's/^ //' || true)"
    T_NPROC="$(t_shell 'getconf _NPROCESSORS_ONLN || nproc' 2>/dev/null || echo 0)"
    T_LOAD="$(t_shell 'cut -d" " -f1-3 /proc/loadavg' 2>/dev/null || echo "")"
fi
[ "$KIND" = qemu ] && T_UNAME="$T_UNAME (qemu-aarch64 user mode on host)"
python3 - "$OUT/meta.json" <<EOF
import json, sys
load = "$T_LOAD".split()
json.dump({
    "run_id": "$RUN_ID",
    "timestamp": "$(date --iso-8601=seconds)",
    "target": {"name": "$TARGET_NAME", "kind": "$KIND", "address": "$TARGET", "pin": "$PIN",
               "emulated": "$KIND" == "qemu"},
    "host": {"uname": "$T_UNAME", "cpu_model": "$T_CPU" or None,
             "logical_cpus": int("${T_NPROC:-0}" or 0) or None} if "$KIND" != "local" else {},
    "cpu_core": $CPU_CORE,
    "load_avg_before": [float(x) for x in load] if load else None,
    "communication_rev": "${COMM_REV:-$(rev "$COMM_WT")}",
    "iceoryx2_rev": "${IOX_REV:-$(rev "$IOX_WT")}",
    "sdv_score_rev": "$(rev "$HERE")",
    "build_config": "${BUILD_CONFIG:-}" or None,
    "iceoryx2": {"payloads": "$IOX_PAYLOADS".split(), "repeats": $IOX_REPEATS, "iterations": $IOX_ITERS},
    "lola_benchmarks": "$LOLA_BENCHMARKS".split(),
}, open(sys.argv[1], "w"), indent=2)
EOF

# --- LoLa --------------------------------------------------------------------------------
if [ "${SKIP_LOLA:-0}" != "1" ]; then
    say "=== LoLa ($LOLA_BIN_DIR) on $TARGET_NAME ==="
    t_push_config
    for T in $LOLA_BENCHMARKS; do
        BIN="$LOLA_BIN_DIR/$T"
        if [ ! -x "$BIN" ] && [ "${BUILD:-0}" = "1" ] && [ "$DRY_RUN" != 1 ]; then
            (cd "$COMM_WT" && bazel build ${BUILD_CONFIG:+--config=$BUILD_CONFIG} -c opt "//$LOLA_PKG:$T") \
                > "$OUT/${T}_build.log" 2>&1 || true
        fi
        if [ ! -x "$BIN" ] && [ "$DRY_RUN" != 1 ]; then
            say "skip $T: $BIN not built (set BUILD=1)"; continue
        fi
        say "--- $T"
        t_push "$BIN"
        CMD="$(t_cmd "$BIN" --benchmark_out="$(t_out "$T.json")" --benchmark_out_format=json $LOLA_ARGS)"
        if [ "$DRY_RUN" = 1 ]; then t_shell "$CMD"; else
            t_shell "$CMD" > "$OUT/$T.log" 2>&1 || say "$T exited with $? (see $OUT/$T.log)"
            grep -E '_(mean|median|cv) ' "$OUT/$T.log" || true
        fi
        case "$KIND" in ssh|adb) t_pull "$REMOTE_DIR/$T.json" "$OUT" || say "could not fetch $T.json" ;; esac
    done
fi

# --- iceoryx2 ----------------------------------------------------------------------------
if [ "${SKIP_ICEORYX:-0}" != "1" ]; then
    say "=== iceoryx2 ($IOX_BIN) on $TARGET_NAME ==="
    if [ ! -x "$IOX_BIN" ] && [ "${BUILD:-0}" = "1" ] && [ "$DRY_RUN" != 1 ]; then
        (cd "$IOX_WT" && cargo build --release ${CARGO_TARGET:+--target $CARGO_TARGET} -p benchmark-publish-subscribe-api) \
            > "$OUT/iox2_build.log" 2>&1 || true
    fi
    if [ ! -x "$IOX_BIN" ] && [ "$DRY_RUN" != 1 ]; then
        say "skip iceoryx2: $IOX_BIN not built (set BUILD=1)"
    else
        t_push "$IOX_BIN"
        for P in $IOX_PAYLOADS; do
            for R in $(seq 1 "$IOX_REPEATS"); do
                say "--- payload $P B, repeat $R/$IOX_REPEATS"
                # iceoryx2 keeps its state in /tmp/iceoryx2 and /dev/shm; start every run clean
                CLEAN="rm -rf /tmp/iceoryx2 /dev/shm/iox2_* 2>/dev/null; true"
                CMD="$(t_cmd "$IOX_BIN" --bench-all -i "$IOX_ITERS" -p "$P" --cpu-core "$CPU_CORE")"
                # the binary pins itself with --cpu-core; drop the outer pin for it
                CMD="${CMD/$PIN /}"
                if [ "$DRY_RUN" = 1 ]; then t_shell "$CLEAN; $CMD"; else
                    t_shell "$CLEAN; $CMD" > "$OUT/iox2_api_p${P}_r${R}.log" 2>&1 || say "iceoryx2 run failed (see log)"
                fi
            done
        done
    fi
fi

echo "Raw results in $OUT"
