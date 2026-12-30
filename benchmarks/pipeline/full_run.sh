#!/usr/bin/env bash
# Everything in one command: build what is missing, load scenario, profile, gate, dashboard.
#
#   bash full_run.sh [target name]        default: linux-<cpu>, or wsl2-<cpu>
#
#   BIN     folder for the binaries (default ./bin): reference/, candidate/ (LoLa), iceoryx2/ and, if
#           the candidate has another iceoryx2, iceoryx2-candidate/.
#           Folders that already exist are used as they are; delete one to build it again.
#   RUN_ID  name of the results folder (default: date and time)
#   SKIP    words out of "scenario profile", for example SKIP=profile where perf is not allowed
# Versions, core, rounds and limits: config.toml. Exit status as in ab_run.sh; the dashboard is
# written in every case.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"
ARCH="$(uname -m)"
OS=linux; ! grep -qi microsoft /proc/sys/kernel/osrelease || OS=wsl2
export TARGET_NAME="${1:-${TARGET_NAME:-$OS-$ARCH}}" RUN_ID="${RUN_ID:-$(date +%Y%m%d-%H%M%S)}"
BIN="${BIN:-$HERE/bin}"; mkdir -p "$BIN"; BIN="$(cd "$BIN" && pwd)"
OUT="$HERE/results/$TARGET_NAME/$RUN_ID"; mkdir -p "$OUT"
skip() { case " ${SKIP:-} " in *" $1 "*) return 0 ;; *) return 1 ;; esac; }

[ -d "$BIN/reference" ] || bash "$HERE/build_lola.sh" "$REF_COMM" "$ARCH" "$BIN/reference"
[ -d "$BIN/candidate" ] || SCENARIO=0 bash "$HERE/build_lola.sh" "$CAND_COMM" "$ARCH" "$BIN/candidate"
[ -d "$BIN/iceoryx2" ] || bash "$HERE/build_iceoryx2.sh" "$BIN/iceoryx2"
if [ "$CAND_IOX" != "$REF_IOX" ]; then
    [ -d "$BIN/iceoryx2-candidate" ] || SCENARIO=0 IOX_VERSION="$CAND_IOX" bash "$HERE/build_iceoryx2.sh" "$BIN/iceoryx2-candidate"
    export CAND_IOX_BIN="$BIN/iceoryx2-candidate/benchmark-publish-subscribe-api"
fi

if ! skip scenario; then
    TMP="$(mktemp -d)"
    # shellcheck disable=SC2086
    DURATION="$SCENARIO_DURATION" ROUNDS="$SCENARIO_ROUNDS" IOX_BIN="$BIN/iceoryx2/scenario-iceoryx2" \
        LOLA_BIN="$BIN/reference/scenario_lola" sh "$HERE/../vehicle-scenario/run_scenario.sh" "$TMP" $SCENARIO_CASES
    python3 "$HERE/../vehicle-scenario/analyze.py" "$TMP" > /dev/null
    mkdir -p "$OUT/scenario"; cp "$TMP"/{results.json,report.md,info.txt} "$OUT/scenario/"
    echo "The records of every message are in $TMP"
fi
if ! skip profile; then
    REF_LOLA="$BIN/reference" CAND_LOLA="$BIN/candidate" OUT="$OUT/profile" \
        IOX_PROF_BIN="$BIN/iceoryx2/benchmark-publish-subscribe-api-profile" bash "$HERE/profile.sh" \
        || echo "WARNING: a profile is missing, see $OUT/profile"
fi
rc=0
REF_LOLA="$BIN/reference" CAND_LOLA="$BIN/candidate" OUT="$OUT" \
    IOX_BIN="$BIN/iceoryx2/benchmark-publish-subscribe-api" bash "$HERE/ab_run.sh" || rc=$?
python3 "$HERE/dashboard.py"
exit $rc
