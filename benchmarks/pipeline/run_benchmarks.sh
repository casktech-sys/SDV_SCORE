#!/usr/bin/env bash
# Run the LoLa (Google Benchmark) and iceoryx2 API benchmarks and write raw results to
# results/<timestamp>/ (or $OUT). Nothing is pushed or changed in the benchmark worktrees.
#
#   LoLa:     each binary in bazel-bin with --benchmark_out=<name>.json --benchmark_out_format=json
#             (console table kept in <name>.log), pinned with taskset to $CPU_CORE
#   iceoryx2: benchmark-publish-subscribe-api --bench-all at each payload, $IOX_REPEATS times,
#             pinned with --cpu-core $CPU_CORE -> iox2_api_p<payload>_r<n>.log
#   meta.json: timestamp, git revisions of both worktrees, core, load average, settings
#
# Environment (all optional):
#   COMM_WT       LoLa worktree with built binaries      (default ~/score/communication-pr)
#   IOX_WT        iceoryx2 worktree                      (default ~/score/iceoryx2-pr)
#   CPU_CORE      core to pin to                         (default 2)
#   LOLA_BENCHMARKS  space separated binary names        (default: all six, see below)
#   IOX_PAYLOADS  (default "64 4096 5242880")   IOX_REPEATS (default 5)   IOX_ITERS (default 1000000)
#   BUILD=1       build missing binaries first (bazel build -c opt / cargo build --release)
#   SKIP_LOLA=1 / SKIP_ICEORYX=1
#   MAX_LOAD      warn when the 1-minute load average is above this (default 2)
#   OUT           output folder (default <this folder>/results/<YYYYmmdd-HHMMSS>)
set -euo pipefail
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY

HERE="$(cd "$(dirname "$0")" && pwd)"
COMM_WT="${COMM_WT:-$HOME/score/communication-pr}"
IOX_WT="${IOX_WT:-$HOME/score/iceoryx2-pr}"
CPU_CORE="${CPU_CORE:-2}"
LOLA_BENCHMARKS="${LOLA_BENCHMARKS:-lola_set_receive_handler_benchmark lola_event_latency_benchmark lola_method_call_benchmark lola_allocate_send_benchmark lola_get_new_samples_benchmark lola_get_num_new_samples_available_benchmark}"
IOX_PAYLOADS="${IOX_PAYLOADS:-64 4096 5242880}"
IOX_REPEATS="${IOX_REPEATS:-5}"
IOX_ITERS="${IOX_ITERS:-1000000}"
MAX_LOAD="${MAX_LOAD:-2}"
RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
OUT="${OUT:-$HERE/results/$RUN_ID}"
LOLA_PKG=score/mw/com/performance_benchmarks/api_microbenchmarks
mkdir -p "$OUT"

load1="$(cut -d' ' -f1 /proc/loadavg)"
if awk -v l="$load1" -v m="$MAX_LOAD" 'BEGIN{exit !(l>m)}'; then
    echo "WARNING: load average is $load1 (> $MAX_LOAD). Results will be noisy; rerun on an idle machine."
fi

rev() { (cd "$1" 2>/dev/null && git rev-parse --short=12 HEAD 2>/dev/null) || echo unknown; }
python3 - "$OUT/meta.json" <<EOF
import json, sys
json.dump({
    "run_id": "$RUN_ID",
    "timestamp": "$(date --iso-8601=seconds)",
    "cpu_core": $CPU_CORE,
    "load_avg_before": [float(x) for x in "$(cut -d' ' -f1-3 /proc/loadavg)".split()],
    "communication_rev": "$(rev "$COMM_WT")",
    "iceoryx2_rev": "$(rev "$IOX_WT")",
    "sdv_score_rev": "$(rev "$HERE")",
    "iceoryx2": {"payloads": "$IOX_PAYLOADS".split(), "repeats": $IOX_REPEATS, "iterations": $IOX_ITERS},
    "lola_benchmarks": "$LOLA_BENCHMARKS".split(),
}, open(sys.argv[1], "w"), indent=2)
EOF

if [ "${SKIP_LOLA:-0}" != "1" ]; then
    echo "=== LoLa ($COMM_WT) ==="
    cd "$COMM_WT"
    for T in $LOLA_BENCHMARKS; do
        BIN="bazel-bin/$LOLA_PKG/$T"
        if [ ! -x "$BIN" ] && [ "${BUILD:-0}" = "1" ]; then
            bazel build -c opt "//$LOLA_PKG:$T" > "$OUT/${T}_build.log" 2>&1 || true
        fi
        if [ ! -x "$BIN" ]; then
            echo "skip $T: $BIN not built (set BUILD=1)"; continue
        fi
        echo "--- $T"
        taskset -c "$CPU_CORE" "$BIN" --benchmark_out="$OUT/$T.json" --benchmark_out_format=json \
            > "$OUT/$T.log" 2>&1 || echo "$T exited with $? (see $OUT/$T.log)"
        grep -E '_(mean|median|cv) ' "$OUT/$T.log" || true
    done
fi

if [ "${SKIP_ICEORYX:-0}" != "1" ]; then
    echo "=== iceoryx2 ($IOX_WT) ==="
    cd "$IOX_WT"
    BIN=./target/release/benchmark-publish-subscribe-api
    if [ ! -x "$BIN" ] && [ "${BUILD:-0}" = "1" ]; then
        cargo build --release -p benchmark-publish-subscribe-api > "$OUT/iox2_build.log" 2>&1 || true
    fi
    if [ ! -x "$BIN" ]; then
        echo "skip iceoryx2: $BIN not built (set BUILD=1)"
    else
        for P in $IOX_PAYLOADS; do
            for R in $(seq 1 "$IOX_REPEATS"); do
                rm -rf /tmp/iceoryx2 /dev/shm/iox2_* 2>/dev/null || true
                echo "--- payload $P B, repeat $R/$IOX_REPEATS"
                "$BIN" --bench-all -i "$IOX_ITERS" -p "$P" --cpu-core "$CPU_CORE" \
                    > "$OUT/iox2_api_p${P}_r${R}.log" 2>&1 || echo "iceoryx2 run failed (see log)"
            done
        done
    fi
fi

echo "Raw results in $OUT"
