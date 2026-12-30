#!/usr/bin/env bash
# Build here, deploy to a Linux board, measure there, bring the results back.
# The board needs only a shell and ssh: no compiler, no Python, no internet.
#
#   bash board_run.sh prep                                    build everything for Arm64 (uses no board time)
#   BOARD=my-board BOARD_SSH=root@192.168.1.20 bash board_run.sh run            any board you reach over ssh
#   BOARD=iq9075 KEY=qdc.pem SESSION=203658 bash board_run.sh run      a Qualcomm Device Cloud board
#
#   BOARD      name for the results; Qualcomm Device Cloud results go to results/qdc-<BOARD>/, which is
#              git-ignored and shown only in the private dashboard (report-private/)
#   BIN        folder with reference/, candidate/ (LoLa) and iceoryx2/ (default ./bin-<ARCH>)
#   ARCH       aarch64 (default) or x86_64
#   LIB_DIR    libstdc++ of the toolchain, used only if the one of the board is too old (default BIN/lib)
#   SKIP       words out of "scenario profile"
#   CPU_CORE   default: the fastest core of the board. More settings: qdc_session.sh
# On the board: the gate (reference, control, candidate), the load scenario, and a profile if it has perf.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
MODE="${1:-}"
case "$MODE" in prep|run) ;; *) awk 'NR>1 && !/^#/{exit} NR>1' "$0"; exit 2 ;; esac
: "${BOARD:=board}"
USER_CORE="${CPU_CORE:-}"
CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"
ARCH="${ARCH:-aarch64}"
BIN="${BIN:-$HERE/bin-$ARCH}"; mkdir -p "$BIN"; BIN="$(cd "$BIN" && pwd)"
IOX=benchmark-publish-subscribe-api

if [ "$MODE" = prep ]; then
    [ -x "$BIN/reference/scenario_lola" ] || bash "$HERE/build_lola.sh" "$REF_COMM" "$ARCH" "$BIN/reference"
    [ -x "$BIN/candidate/lola_allocate_send_benchmark" ] || SCENARIO=0 bash "$HERE/build_lola.sh" "$CAND_COMM" "$ARCH" "$BIN/candidate"
    [ -x "$BIN/iceoryx2/scenario-iceoryx2" ] || bash "$HERE/build_iceoryx2.sh" "$BIN/iceoryx2" "$ARCH"
fi
export BOARD GATE_BIN="$BIN" BIN_DIR="$BIN/reference" COMM_WT="$BIN/reference" IOX_BIN="$BIN/iceoryx2/$IOX" SKIP="${SKIP:-}"
export CPU_CORE="$USER_CORE"
if [ -z "${LIB_DIR:-}" ] && [ -f "$BIN/lib/libstdc++.so.6" ]; then export LIB_DIR="$BIN/lib"; fi
if [ -n "${BOARD_SSH:-}" ]; then
    export DIRECT=1 USER_NAME="${BOARD_SSH%@*}" HOST="${BOARD_SSH#*@}" PORT="${PORT:-22}" TARGET_NAME="${TARGET_NAME:-$BOARD}"
fi
bash "$HERE/qdc_session.sh" "$MODE"
if [ "$MODE" = run ]; then python3 "$HERE/dashboard.py" --private; fi
