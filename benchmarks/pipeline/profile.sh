#!/usr/bin/env bash
# Record where the time goes in one benchmark per library, with Linux perf, and draw flamegraphs.
#
#   REF_LOLA=<dir> [CAND_LOLA=<dir>] IOX_PROF_BIN=<file> OUT=<results dir>/profile bash profile.sh
#
# The CPU clock event is used because cloud machines and WSL2 do not offer the hardware cycle counter.
# LoLa is built with frame pointers by its own toolchain. For iceoryx2 build a separate binary:
#   CARGO_PROFILE_RELEASE_STRIP=false RUSTFLAGS="-C force-frame-pointers=yes" \
#       cargo build --release -p benchmark-publish-subscribe-api --target-dir target-prof
#
#   PERF     perf binary (default: the newest /usr/lib/linux-tools*/perf, else perf from the PATH)
# perf needs permission: sudo sysctl kernel.perf_event_paranoid=1
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"
OUT="${OUT:?set OUT}"; mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
if [ -z "${PERF:-}" ]; then
    # /usr/bin/perf on Ubuntu is a wrapper that refuses to run when the kernel version differs
    PERF="$(find /usr/lib/linux-tools* -name perf \( -type f -o -type l \) 2>/dev/null | sort -V | tail -1 || true)"
    PERF="${PERF:-perf}"
fi
"$PERF" --version >/dev/null 2>&1 || { echo "perf not found (Ubuntu: apt install linux-tools-generic)" >&2; exit 2; }

record() {  # name, title, folder, command...
    local name="$1" title="$2" dir="$3"; shift 3
    echo "=== profile $name"
    (cd "$dir" && "$PERF" record -q -e cpu-clock:u -F "$PROFILE_HZ" --call-graph fp -o "$OUT/$name.data" -- \
        taskset -c "$CPU_CORE" "$@") > "$OUT/$name.log" 2>&1 || { tail -5 "$OUT/$name.log"; return 1; }
    "$PERF" script -i "$OUT/$name.data" -F comm,tid,time,event,ip,sym,dso 2>/dev/null \
        | python3 "$HERE/flamegraph.py" fold --out "$OUT/$name.folded" || return 1
    python3 "$HERE/flamegraph.py" svg "$OUT/$name.folded" --title "$title" --out "$OUT/$name.svg" || return 1
    rm -f "${OUT:?}/${name:?}.data"
}
lola() {  # name, folder, version
    record "$1" "LoLa $3, Allocate and Send" "$2" "$2/lola_allocate_send_benchmark" \
        "--benchmark_filter=$PROFILE_LOLA_FILTER" "--benchmark_min_time=${PROFILE_LOLA_SECONDS}s" --benchmark_repetitions=1
}
rc=0
[ -z "${REF_LOLA:-}" ] || lola lola-reference "$REF_LOLA" "$REF_COMM" || rc=2
[ -z "${CAND_LOLA:-}" ] || lola lola-candidate "$CAND_LOLA" "$CAND_COMM" || rc=2
if [ -n "${IOX_PROF_BIN:-}" ]; then
    record iceoryx2 "iceoryx2 $REF_IOX, loan, send and receive" / "$IOX_PROF_BIN" --bench-ipc \
        -i "$PROFILE_IOX_ITERS" -p "$PROFILE_IOX_PAYLOAD" --cpu-core "$CPU_CORE" || rc=2
fi
exit $rc
