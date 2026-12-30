#!/bin/sh
# Run the vehicle scenario for one or both libraries. Plain sh, so it also runs on a small board.
#
#   sh run_scenario.sh <out_dir> [case ...]          default cases: all five
#
#   idle       nothing else runs
#   busy       one busy loop per CPU core
#   slow_sub   the recorder holds every sample for HOLD_MS
#   crash_sub  the display is killed (SIGKILL) after 1/3 of the run and restarted after 2/3
#   crash_pub  the radar publisher is killed after 1/3 and restarted after 2/3
#
# Processes: 4 publishers (camera, radar, state, diag) and 4 subscribers:
#   perception (camera, radar, state)   display (camera)
#   diagnostics (state, diag)           recorder (all four)
#
# Environment:
#   IOX_BIN    scenario-iceoryx2 (iceoryx2 is skipped if unset)
#   LOLA_BIN   scenario_lola (LoLa is skipped if unset); its two config files are read from lola/
#   DURATION   seconds the publishers run (default 20)    ROUNDS (default 1)    HOLD_MS (default 200)
#   PREFIX     put in front of every publisher and subscriber, e.g. "chrt -f 50" or "taskset -c 4-7"
set -u
OUT="${1:?usage: run_scenario.sh <out_dir> [case ...]}"; shift
CASES="${*:-idle busy slow_sub crash_sub crash_pub}"
DURATION="${DURATION:-20}"; ROUNDS="${ROUNDS:-1}"; HOLD_MS="${HOLD_MS:-200}"; PREFIX="${PREFIX:-}"
HERE="$(cd "$(dirname "$0")" && pwd)"
LOLA_BIN="${LOLA_BIN:-}" IOX_BIN="${IOX_BIN:-}"
[ -n "$IOX_BIN$LOLA_BIN" ] || { echo "set IOX_BIN, LOLA_BIN or both" >&2; exit 2; }
export MW_LOG_CONFIG_FILE="$HERE/lola/logging.json"
CORES="$(getconf _NPROCESSORS_ONLN)"
THIRD=$((DURATION / 3)); [ "$THIRD" -ge 1 ] || { echo "DURATION is too short" >&2; exit 2; }
mkdir -p "$OUT" && OUT="$(cd "$OUT" && pwd)" || exit 2
PIDS=""
trap 'kill -9 $PIDS 2>/dev/null; exit 130' INT TERM

start() {  # name, args for the scenario binary...; sets PID
    n="$1"; shift
    # LoLa's crash recovery needs an id per application that stays the same after a restart
    case "$n" in
        pub_camera) id=1 ;; pub_radar) id=2 ;; pub_state) id=3 ;; pub_diag) id=4 ;;
        perception) id=5 ;; display) id=6 ;; diagnostics) id=7 ;; *) id=8 ;;
    esac
    export SCENARIO_LOLA_CONFIG="$OUT/lola_config_$id.json"
    $PREFIX "$BIN" "$@" >> "$DIR/$n.log" 2>&1 &
    PID=$!; PIDS="$PIDS $PID"
}
pub() { start "pub_$1" pub "$1" "$2" "$3" "$DIR/pub_$1.$3.rec"; }
sub() { start "$1" sub "$2" "$3" "$4" "$DIR/sub_$1.$5"; }
now() {  # CLOCK_MONOTONIC in ns, the clock of the records
    if [ -n "$IOX_BIN" ]; then "$IOX_BIN" now; else python3 -c 'import time; print(time.monotonic_ns())'; fi
}
burn() {
    if [ -n "$IOX_BIN" ]; then exec "$IOX_BIN" burn "$1"; else timeout "$1" sh -c 'while :; do :; done'; [ $? = 124 ]; fi
}
mark() { echo "$1 $(now)" >> "$DIR/events.txt"; }

run_case() {  # library, case, round
    DIR="$OUT/$1/$2/r$3"; mkdir -p "$DIR"; rm -f "$DIR"/*
    case "$1" in iceoryx2) BIN="$IOX_BIN" ;; *) BIN="$LOLA_BIN" ;; esac
    echo "--- $1 $2, round $3 of $ROUNDS ($DURATION s)"
    PIDS=""; SUB_TIME=$((DURATION + 3)); hold=0
    [ "$2" = slow_sub ] && hold="$HOLD_MS"
    if [ "$2" = busy ]; then
        i=0; while [ "$i" -lt "$CORES" ]; do
            burn "$((DURATION + 2))" & PIDS="$PIDS $!"; i=$((i + 1))
        done
    fi
    pub camera "$DURATION" 0
    pub radar "$DURATION" 0; radar=$PID
    pub state "$DURATION" 0
    pub diag "$DURATION" 0
    sub perception camera,radar,state "$SUB_TIME" 0 0
    sub display camera "$SUB_TIME" 0 0; display=$PID
    sub diagnostics state,diag "$SUB_TIME" 0 0
    sub recorder camera,radar,state,diag "$SUB_TIME" "$hold" 0
    mark start
    case "$2" in crash_sub|crash_pub)
        [ "$2" = crash_sub ] && victim=$display || victim=$radar
        sleep "$THIRD"; mark kill; kill -9 "$victim"; wait "$victim" 2>/dev/null
        sleep "$THIRD"; mark restart
        if [ "$2" = crash_sub ]; then sub display camera "$((SUB_TIME - 2 * THIRD))" 0 1
        else pub radar "$((DURATION - 2 * THIRD))" 1; fi ;;
    esac
    bad=""
    for p in $PIDS; do
        wait "$p" 2>/dev/null; rc=$?
        [ "$rc" = 0 ] || [ "$p" = "${victim:-}" ] || bad="$bad $rc"
    done
    victim=""
    [ -z "$bad" ] || { echo "a process failed, exit codes:$bad (see $DIR/*.log)"; echo "failed$bad" > "$DIR/failed.txt"; }
}

{ echo "uname: $(uname -srm)"; echo "cores: $CORES"; echo "duration_s: $DURATION"; echo "hold_ms: $HOLD_MS"
  echo "prefix: $PREFIX"; echo "loadavg_before: $(cat /proc/loadavg)"; } > "$OUT/info.txt"
if [ -n "$LOLA_BIN" ]; then
    for id in 1 2 3 4 5 6 7 8; do
        sed "s/\"applicationID\": 0/\"applicationID\": 700$id/" "$HERE/lola/mw_com_config.json" > "$OUT/lola_config_$id.json" || exit 2
    done
fi
r=1
while [ "$r" -le "$ROUNDS" ]; do
    for c in $CASES; do   # both libraries back to back, so slow drift of the machine hits both
        case "$c" in idle|busy|slow_sub|crash_sub|crash_pub) ;; *) echo "unknown case $c" >&2; exit 2 ;; esac
        [ -z "$IOX_BIN" ] || run_case iceoryx2 "$c" "$r"
        [ -z "$LOLA_BIN" ] || run_case lola "$c" "$r"
    done
    r=$((r + 1))
done
echo "Records in $OUT. Next: python3 analyze.py $OUT"
