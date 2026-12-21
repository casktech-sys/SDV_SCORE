#!/usr/bin/env bash
# Full flow: run -> normalize -> history -> regression check -> LoLa vs iceoryx2 comparison.
#
#   bash pipeline.sh                      run everything (see run_benchmarks.sh for its variables)
#   SKIP_RUN=1 OUT=results/<id> bash pipeline.sh   only process an existing results folder
#   BASELINE=baseline/<file>.json         baseline to compare against
#                                         (default baseline/baseline-20261218.json)
#   NO_HISTORY=1                          do not append to history/runs.jsonl
#
# Exit status is the regression check's: 1 when a regression was found.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
export OUT="${OUT:-$HERE/results/$RUN_ID}"
BASELINE="${BASELINE:-$HERE/baseline/baseline-20261218.json}"
THRESHOLDS="${THRESHOLDS:-$HERE/baseline/thresholds.json}"

if [ "${SKIP_RUN:-0}" != "1" ]; then
    bash "$HERE/run_benchmarks.sh" || exit 2
fi

HIST=(--history "$HERE/history/runs.jsonl")
[ "${NO_HISTORY:-0}" = "1" ] && HIST=()
python3 "$HERE/normalize.py" "$OUT" --out "$OUT/normalized.json" "${HIST[@]}" || exit 2

python3 "$HERE/detect_regression.py" "$BASELINE" "$OUT/normalized.json" --thresholds "$THRESHOLDS" \
    --json-out "$OUT/regression_report.json" --md-out "$OUT/regression_report.md"
rc=$?

python3 "$HERE/compare_libraries.py" "$OUT/normalized.json" --out "$OUT/comparison.md" > /dev/null
echo "Reports: $OUT/regression_report.md  $OUT/comparison.md"
exit $rc
