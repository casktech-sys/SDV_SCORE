#!/usr/bin/env bash
# Measure a reference, a control and a candidate in turn on one machine, then decide.
#
#   REF_LOLA=<dir> CAND_LOLA=<dir> IOX_BIN=<file> [CAND_IOX_BIN=<file>] bash ab_run.sh
#
# The control is the reference measured a second time. It must come out equal. If it does not, the
# machine is too noisy to judge a benchmark, and the gate says so instead of blaming the candidate.
# Running the three in turn, in reverse order every second round, spreads drift (temperature, power
# state, other tenants of a cloud machine) over all of them.
#
#   REF_LOLA, CAND_LOLA   folders with the LoLa binaries and their score/mw/com/.../config folder
#   IOX_BIN, CAND_IOX_BIN iceoryx2 benchmark-publish-subscribe-api; the candidate only if it differs
#   ONLY=lola | iceoryx2      measure one library; the other one's binaries are then not needed
#   TARGET_NAME, RUN_ID, OUT   results go to results/<target>/<run_id>/ by default
# Everything else comes from config.toml. Board mode (TARGET=user@host, ...) works as in run_benchmarks.sh.
#
# Exit status: 0 pass, 1 regression, 2 run failed, 3 machine too noisy to decide.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"
ONLY="${ONLY:-}"
case "$ONLY" in ""|lola|iceoryx2) ;; *) echo "ONLY is lola or iceoryx2" >&2; exit 2 ;; esac
[ "$ONLY" = iceoryx2 ] || : "${REF_LOLA:?set REF_LOLA}" "${CAND_LOLA:?set CAND_LOLA}"
[ "$ONLY" = lola ] || : "${IOX_BIN:?set IOX_BIN}"
REF_LOLA="${REF_LOLA:-}" CAND_LOLA="${CAND_LOLA:-}" IOX_BIN="${IOX_BIN:-}"
PKG=score/mw/com/performance_benchmarks/api_microbenchmarks
export TARGET_NAME="${TARGET_NAME:-linux-$(uname -m)}"
RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
OUT="${OUT:-$HERE/results/$TARGET_NAME/$RUN_ID}"
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"

one() {  # variant round; called with ||, so set -e does not apply inside
    local lola="$REF_LOLA" comm="$REF_COMM" iox="$IOX_BIN" ioxv="$REF_IOX" skip=0 nolola=0 label
    if [ "$1" = candidate ]; then
        lola="$CAND_LOLA"; comm="$CAND_COMM"; ioxv="$CAND_IOX"
        if [ -n "${CAND_IOX_BIN:-}" ]; then iox="$CAND_IOX_BIN"; else skip=1; fi
    fi
    label="LoLa $comm"
    [ "$ONLY" != lola ] || skip=1
    [ "$ONLY" != iceoryx2 ] || { nolola=1; label="iceoryx2 $ioxv"; }
    echo "=== round $2 of $ROUNDS: $1 ($label)"
    RUN_ID="$RUN_ID-r$2-$1" OUT="$OUT/r$2/$1" COMM_REV="$comm" IOX_REV="$ioxv" SKIP_ICEORYX="$skip" SKIP_LOLA="$nolola" \
        LOLA_BIN_DIR="$lola" LOLA_CWD="${lola:-$OUT}" LOLA_CONFIG_DIR="$lola/$PKG/config" IOX_BIN="$iox" \
        REMOTE_DIR="${REMOTE_DIR:-/tmp/sdv-bench}/$1" bash "$HERE/run_benchmarks.sh" || return 2
    python3 "$HERE/normalize.py" "$OUT/r$2/$1" --out "$OUT/r$2/$1/normalized.json"
}

for r in $(seq 1 "$ROUNDS"); do
    order="reference control candidate"
    [ $((r % 2)) = 1 ] || order="candidate control reference"
    for v in $order; do one "$v" "$r" || exit 2; done
done
python3 "$HERE/gate.py" "$OUT"
