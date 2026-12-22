#!/usr/bin/env bash
# Full flow: run -> normalize -> history -> regression check -> LoLa vs iceoryx2 comparison.
#
#   bash pipeline.sh                                   run on this machine
#   TARGET=user@board LOLA_BIN_DIR=... IOX_BIN=... bash pipeline.sh    run on a board over ssh
#   SKIP_RUN=1 OUT=results/<target>/<run_id> bash pipeline.sh          reprocess an existing folder
#
#   TARGET_NAME   selects results/<target>/ and baseline/<target>/ (default: derived from TARGET,
#                 see run_benchmarks.sh; wsl2-x86_64 on this laptop)
#   BASELINE      baseline file (default baseline/<target>/baseline.json)
#   THRESHOLDS    default baseline/<target>/thresholds.json if present, else baseline/thresholds.json
#   NO_HISTORY=1  do not append to history/runs.jsonl
#
# Exit status: 1 regression found, 2 run/normalize failed or target mismatch, 3 no baseline yet.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"

if [ -z "${TARGET_NAME:-}" ]; then
    case "${TARGET:-}" in
        "")           TARGET_NAME="$(grep -qi microsoft /proc/sys/kernel/osrelease 2>/dev/null && echo wsl2 || echo linux)-$(uname -m)" ;;
        qemu-aarch64) TARGET_NAME=qemu-aarch64 ;;
        adb)          TARGET_NAME=adb ;;
        adb:*)        TARGET_NAME="adb-${TARGET#adb:}" ;;
        *)            TARGET_NAME="${TARGET#*@}" ;;
    esac
fi
export TARGET_NAME
export RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
export OUT="${OUT:-$HERE/results/$TARGET_NAME/$RUN_ID}"
BASELINE="${BASELINE:-$HERE/baseline/$TARGET_NAME/baseline.json}"
if [ -z "${THRESHOLDS:-}" ]; then
    THRESHOLDS="$HERE/baseline/thresholds.json"
    [ -f "$HERE/baseline/$TARGET_NAME/thresholds.json" ] && THRESHOLDS="$HERE/baseline/$TARGET_NAME/thresholds.json"
fi

if [ "${SKIP_RUN:-0}" != "1" ]; then
    bash "$HERE/run_benchmarks.sh" || exit 2
fi

HIST=(--history "$HERE/history/runs.jsonl")
[ "${NO_HISTORY:-0}" = "1" ] && HIST=()
python3 "$HERE/normalize.py" "$OUT" --out "$OUT/normalized.json" "${HIST[@]}" || exit 2

python3 "$HERE/compare_libraries.py" "$OUT/normalized.json" --out "$OUT/comparison.md" > /dev/null

if [ ! -f "$BASELINE" ]; then
    echo "No baseline for target '$TARGET_NAME' yet ($BASELINE). To make this run the baseline:"
    echo "  mkdir -p baseline/$TARGET_NAME && python3 make_baseline.py $OUT/normalized.json --out $BASELINE"
    exit 3
fi
python3 "$HERE/detect_regression.py" "$BASELINE" "$OUT/normalized.json" --thresholds "$THRESHOLDS" \
    --json-out "$OUT/regression_report.json" --md-out "$OUT/regression_report.md"
rc=$?
echo "Reports: $OUT/regression_report.md  $OUT/comparison.md"
exit $rc
