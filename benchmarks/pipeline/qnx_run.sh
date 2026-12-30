#!/usr/bin/env bash
# LoLa on QNX 8.0: build on a Linux PC, measure on a QNX system reached over ssh. Guide: QNX.md
#
#   bash qnx_run.sh check                       are the QNX account, the licence and bazel in place?
#   bash qnx_run.sh prep                        build the reference and the candidate of config.toml
#   QNX_SSH=root@172.31.1.11 bash qnx_run.sh run
#
#   ARCH        x86_64 (default, for a virtual machine) or aarch64 (a board)
#   TARGET_NAME default qnx-vm; keep the qnx- in front, it keeps the results out of git and the public dashboard
#   CPU_CORE    core of the QNX system (default 1)       SSH_OPTS, BIN, ROUNDS as everywhere
# Only LoLa: the iceoryx2 benchmarks need the Rust standard library, which iceoryx2 does not have on QNX 8.0 yet.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ARCH="${ARCH:-x86_64}"; export CPU_CORE="${CPU_CORE:-1}" TARGET_NAME="${TARGET_NAME:-qnx-vm}" ONLY=lola
CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"
BIN="${BIN:-$HERE/bin/qnx-$ARCH}"
case "$TARGET_NAME" in qnx-*) ;; *) echo "TARGET_NAME has to start with qnx-" >&2; exit 2 ;; esac

check() {
    local bad=0
    command -v bazel > /dev/null || { echo "missing: bazel (bazelisk)"; bad=1; }
    { [ -n "${SCORE_QNX_USER:-}" ] && [ -n "${SCORE_QNX_PASSWORD:-}" ]; } || grep -qs "machine *qnx.com" "$HOME/.netrc" \
        || { echo "missing: a line for qnx.com in ~/.netrc"; bad=1; }
    [ -n "$(ls -A /opt/score_qnx/license/licenses 2>/dev/null)" ] \
        || { echo "missing: the QNX licence in /opt/score_qnx/license/licenses"; bad=1; }
    [ $bad = 0 ] && echo "Ready to build for QNX." || { echo "See QNX.md, step 1 and 2."; return 1; }
}
case "${1:-}" in
    check) check ;;
    prep)
        check
        for side in "reference $REF_COMM" "candidate $CAND_COMM"; do
            [ -f "$BIN/${side% *}/REVISION" ] || WORK="${WORK:-/tmp/lola-build-qnx}" SCENARIO=0 \
                bash "$HERE/build_lola.sh" "${side#* }" "qnx-$ARCH" "$BIN/${side% *}"
        done ;;
    run)
        : "${QNX_SSH:?set QNX_SSH=user@address}"
        # shellcheck disable=SC2086
        ssh ${SSH_OPTS:-} "$QNX_SSH" 'uname -a; df -h /tmp 2>/dev/null; true'
        rc=0
        TARGET="$QNX_SSH" PIN_CMD="on -C {core}" REF_LOLA="$BIN/reference" CAND_LOLA="$BIN/candidate" bash "$HERE/ab_run.sh" || rc=$?
        env -u ONLY python3 "$HERE/dashboard.py" --private
        exit $rc ;;
    *) sed -n '2,/^set /p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 2 ;;
esac
