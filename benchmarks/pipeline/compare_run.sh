#!/usr/bin/env bash
# LoLa and iceoryx2 side by side on this machine: every core idle and busy, faults, and the cost per call.
# This only reports. It never passes or fails a change; that is library_gate.sh.
#
#   bash compare_run.sh [target name]
#
#   REF_COMM, REF_IOX   versions (default: [reference] in config.toml; the newest upstream commits:
#                       set -a; eval "$(python3 upstream.py upstream | sed -n 's/^CAND/REF/p')"; set +a)
#   BIN      folder with reference/ and iceoryx2/; missing ones are built
#   RUN_ID   name of the results folder. ROUNDS, CPU_CORE, SCENARIO_*: config.toml
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"
ARCH="$(uname -m)"
export TARGET_NAME="${1:-${TARGET_NAME:-linux-$ARCH}}" RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}" ONLY=comparison
BIN="${BIN:-$HERE/bin/comparison-$REF_COMM-$REF_IOX}"; mkdir -p "$BIN"; BIN="$(cd "$BIN" && pwd)"
OUT="$HERE/results/$TARGET_NAME/$RUN_ID"; mkdir -p "$OUT"
PKG=score/mw/com/performance_benchmarks/api_microbenchmarks
scenario=current; [ "$REF_IOX" != v0.5.0 ] || scenario=1
[ -d "$BIN/reference" ] || bash "$HERE/build_lola.sh" "$REF_COMM" "$ARCH" "$BIN/reference"
[ -d "$BIN/iceoryx2" ] || PROFILE=0 SCENARIO=$scenario IOX_VERSION="$REF_IOX" bash "$HERE/build_iceoryx2.sh" "$BIN/iceoryx2"

TMP="$(mktemp -d)"
# shellcheck disable=SC2086
DURATION="$SCENARIO_DURATION" ROUNDS="$SCENARIO_ROUNDS" IOX_BIN="$BIN/iceoryx2/scenario-iceoryx2" \
    LOLA_BIN="$BIN/reference/scenario_lola" sh "$HERE/../vehicle-scenario/run_scenario.sh" "$TMP" $SCENARIO_CASES
python3 "$HERE/../vehicle-scenario/analyze.py" "$TMP"
mkdir -p "$OUT/scenario"; cp "$TMP"/{results.json,report.md,info.txt} "$OUT/scenario/"
rm -rf "${TMP:?}"
for r in $(seq 1 "$ROUNDS"); do
    echo "=== pass $r of $ROUNDS"
    RUN_ID="$RUN_ID-p$r" OUT="$OUT/p$r" COMM_REV="$REF_COMM" IOX_REV="$REF_IOX" LOLA_BIN_DIR="$BIN/reference" \
        LOLA_CWD="$BIN/reference" LOLA_CONFIG_DIR="$BIN/reference/$PKG/config" \
        IOX_BIN="$BIN/iceoryx2/benchmark-publish-subscribe-api" bash "$HERE/run_benchmarks.sh"
    python3 "$HERE/normalize.py" "$OUT/p$r" --out "$OUT/p$r/normalized.json"
done
python3 "$HERE/report_run.py" "$RUN_ID" --out "$OUT/report"
