#!/usr/bin/env bash
# The pipeline for a change in one library, stage by stage. A stage only runs if the one before passed.
#
#   bash library_gate.sh <lola|iceoryx2> <before> <after> [stage ...]
#
#   build        the library, the benchmarks and the load scenario, before and after the change
#   functional   the library's own tests for the communication part, with the change
#   integration  8 processes exchange data through the library, also when a sender is killed and restarted
#   benchmark    before, before again (control) and after, measured in turn
#   gate         fails if the change made a benchmark slower in every round
#   report       dashboard with only this change
# Without stage names all six run. GitHub runs them as separate jobs (.github/workflows/library-gate.yml).
#
#   SOURCE       repository with both versions: URL or local clone (default: the upstream repository)
#   EXTRA_PATCH  patch that turns <before> into <after>, if there is no commit yet;
#                <after> is then <before>+<name>, for example 925a2c4+slow
#   ARCH         build for another CPU: aarch64 on an x86_64 machine (build stage only)
#   EXPECT=fail  for the self-test of the pipeline: the gate stage passes only if a slowdown was found
#   TARGET_NAME, RUN_ID   results go to results/<target>/<run id>
#   BIN, WORK    folders for binaries and checkouts
# Needs: git, python3 (3.11); for LoLa bazelisk; for iceoryx2 cargo and libclang-dev. Exit status: 0 all
# stages passed, 1 a stage failed, 2 it could not run, 3 the machine was too noisy to decide.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
[ $# -ge 3 ] || { sed -n '2,/^set /p' "$0" | sed '$d; s/^# \{0,1\}//' >&2; exit 2; }
export ONLY="$1"; BEFORE="$2" AFTER="$3"; shift 3
case "$ONLY" in lola|iceoryx2) ;; *) echo "the library is lola or iceoryx2, not $ONLY" >&2; exit 2 ;; esac
STAGES="${*:-build functional integration benchmark gate report}"
HOST_ARCH="$(uname -m)"; ARCH="${ARCH:-$HOST_ARCH}"
export TARGET_NAME="${TARGET_NAME:-linux-$HOST_ARCH}" RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
key="$(printf '%s' "$BEFORE-$AFTER" | tr -c 'A-Za-z0-9.+\n' _)"
BIN="${BIN:-$HERE/bin/$ONLY-$key}"; mkdir -p "$BIN"; BIN="$(cd "$BIN" && pwd)"
export WORK="${WORK:-/tmp/library-gate/$ONLY}"
OUT="$HERE/results/$TARGET_NAME/$RUN_ID"; mkdir -p "$OUT"
if [ "$ONLY" = lola ]; then export REF_COMM="$BEFORE" CAND_COMM="$AFTER"
else export REF_IOX="$BEFORE" CAND_IOX="$AFTER"; fi
if [ -n "${EXTRA_PATCH:-}" ]; then EXTRA_PATCH="$(cd "$(dirname "$EXTRA_PATCH")" && pwd)/$(basename "$EXTRA_PATCH")"; fi
CHANGE="${EXTRA_PATCH:-}"; unset EXTRA_PATCH

build_side() {  # before|after, version, patch, scenario
    [ ! -f "$BIN/$1/REVISION" ] || return 0
    local e=(EXTRA_PATCH="$3" SCENARIO="$4" PROFILE=0)
    if [ "$ONLY" = lola ]; then env "${e[@]}" bash "$HERE/build_lola.sh" "$2" "$ARCH" "$BIN/$1"
    else env "${e[@]}" IOX_VERSION="$2" bash "$HERE/build_iceoryx2.sh" "$BIN/$1" "$ARCH"; fi
}
stage_build() {
    local scenario=1; [ "$ONLY" = lola ] || scenario=current
    build_side after "$AFTER" "$CHANGE" "$scenario" && build_side before "$BEFORE" "" 0
}
stage_functional() {
    # Without our benchmark patches: exactly the code that would be merged
    local wt="$WORK/$AFTER.tests" url=https://github.com/eclipse-score/communication.git
    [ "$ONLY" = lola ] || url=https://github.com/eclipse-iceoryx/iceoryx2.git
    [ -d "$wt" ] || { mkdir -p "$WORK"; EXTRA_PATCH="$CHANGE" bash "$HERE/checkout.sh" "${SOURCE:-$url}" "$AFTER" "$wt"; } || return
    cd "$wt" || return
    if [ "$ONLY" = lola ]; then
        bazel test --build_tests_only --test_output=errors ${BAZEL_TEST_FLAGS:-} -- ${LOLA_TESTS:-//score/mw/com/impl:all //score/mw/com/impl/bindings/lola:all}
    else
        if [ -z "${LIBCLANG_PATH:-}" ]; then
            local lib; lib="$(find /usr/lib "$HOME/.local" -name 'libclang*.so*' 2>/dev/null | sort -V | tail -1 || true)"
            [ -z "$lib" ] || export LIBCLANG_PATH="${lib%/*}"
        fi
        cargo test ${IOX_TESTS:--p iceoryx2 -p iceoryx2-conformance-tests}
    fi
}
stage_integration() {
    local tmp; tmp="$(mktemp -d)"
    if [ "$ONLY" = lola ]; then export LOLA_BIN="$BIN/after/scenario_lola" IOX_BIN=""
    else export IOX_BIN="$BIN/after/scenario-iceoryx2" LOLA_BIN=""; fi
    DURATION="${DURATION:-15}" ROUNDS=1 sh "$HERE/../vehicle-scenario/run_scenario.sh" "$tmp" idle busy crash_pub || return 2
    local rc=0; python3 "$HERE/../vehicle-scenario/analyze.py" "$tmp" --check || rc=$?
    mkdir -p "$OUT/scenario"; cp "$tmp"/{results.json,report.md,info.txt} "$OUT/scenario/" || true
    if [ $rc = 0 ]; then rm -rf "${tmp:?}"; else echo "Logs of every process: $tmp"; fi
    return $rc
}
stage_benchmark() {     # ab_run.sh also decides; whether that blocks is up to the gate stage
    local rc=0
    if [ "$ONLY" = lola ]; then export REF_LOLA="$BIN/before" CAND_LOLA="$BIN/after"
    else export IOX_BIN="$BIN/before/benchmark-publish-subscribe-api" CAND_IOX_BIN="$BIN/after/benchmark-publish-subscribe-api"; fi
    rm -f "$OUT/gate.json"
    OUT="$OUT" bash "$HERE/ab_run.sh" || rc=$?
    [ -f "$OUT/gate.json" ] || return "$((rc ? rc : 2))"
}
stage_gate() {
    local rc=0; decide || rc=$?
    [ "${EXPECT:-pass}" = fail ] || return $rc
    if [ $rc = 1 ]; then echo "This change was made slow on purpose, and the gate caught it."; return 0; fi
    echo "This change was made slow on purpose, but the gate let it through."; return 1
}
decide() {              # all machines of this run
    python3 - "$HERE"/results/*/"$RUN_ID"/gate.json <<'PY'
import json, sys
worst = 0
for path in sys.argv[1:]:
    g = json.load(open(path))
    print(f"{g['target']}: {g['candidate']['name']} against {g['reference']['name']}: {g['verdict']}")
    for r in g["rows"]:
        if r["status"] in ("regression", "missing", "undecided"):
            change = "" if r["change_median"] is None else f" {r['change_median'] * 100:+.1f} %"
            print(f"  {r['status']}: {r['id']}{change}")
    worst = max(worst, {"pass": 0, "undecided": 3, "fail": 4}[g["verdict"]])
sys.exit({4: 1}.get(worst, worst))
PY
}
stage_report() {
    local d="$OUT/results-of-this-run" t
    rm -rf "${d:?}"
    for t in "$HERE"/results/*/"$RUN_ID"; do t="$(dirname "$t")"; mkdir -p "$d/$(basename "$t")"; ln -s "$t/$RUN_ID" "$d/$(basename "$t")/$RUN_ID"; done
    python3 "$HERE/dashboard.py" --results "$d" --db "$OUT/results.db" --out "$OUT/report"
    rm -rf "${d:?}"
}

declare -A took=() result=()
rc=0
for s in $STAGES; do
    case "$s" in build|functional|integration|benchmark|gate|report) ;; *) echo "unknown stage $s" >&2; exit 2 ;; esac
    if [ $rc != 0 ] && [ "$s" != report ]; then result[$s]="not run"; continue; fi
    if [ "$s" = report ] && [ $rc != 0 ] && [ ! -f "$OUT/gate.json" ] && [ $# != 1 ]; then result[$s]="not run"; continue; fi
    echo; echo "##### $s"
    t0=$SECONDS; r=0; ( "stage_$s" ) || r=$?
    took[$s]=$((SECONDS - t0))
    result[$s]=passed; [ $r = 0 ] || result[$s]="FAILED ($r)"
    [ $rc != 0 ] || rc=$r
done
echo; echo "$ONLY $AFTER, compared with $BEFORE"
for s in $STAGES; do printf '  %-12s %-12s %s\n' "$s" "${result[$s]}" "${took[$s]:+${took[$s]} s}"; done
if [ $rc = 0 ]; then echo "All stages passed: ready to merge."; else echo "Do not merge."; fi
exit $rc
