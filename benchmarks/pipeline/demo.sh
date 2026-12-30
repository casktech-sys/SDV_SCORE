#!/usr/bin/env bash
# Try the pipelines: a normal change must pass, a change that makes the library slower must be stopped.
#
#   bash demo.sh [iceoryx2|lola] ...        default: iceoryx2
#
# Both changes are small patches in demo/, put on the newest commit of the library's main branch.
# Nothing is pushed anywhere. Everything lands in ./results, /tmp/library-gate and ./bin.
#   QUICK=1   without the library's own tests, small messages only (iceoryx2: about 8 minutes in total)
# Needs: Linux with 4 or more CPUs, git, python3 (3.11); iceoryx2: cargo, libclang-dev; lola: bazelisk.
# Exit status 0: both changes were judged as expected; 3: the machine was too noisy.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; cd "$HERE"
stages="build functional integration benchmark gate report"
if [ "${QUICK:-0}" = 1 ]; then stages="build integration benchmark gate report"; export IOX_PAYLOADS="${IOX_PAYLOADS:-64}"; fi
[ $# -gt 0 ] || set -- iceoryx2
CONF="$(python3 upstream.py upstream)"
stamp="$(date +%Y%m%d-%H%M%S)" ok=0 lines=()
for lib in "$@"; do
    case "$lib" in
        lola) main="$(sed -n 's/^CAND_COMM=//p' <<<"$CONF")" ;;
        iceoryx2) main="$(sed -n 's/^CAND_IOX=//p' <<<"$CONF")" ;;
        *) echo "the library is lola or iceoryx2, not $lib" >&2; exit 2 ;;
    esac
    for change in harmless slow; do
        echo; echo "################ $lib: a $change change"
        rc=0
        # shellcheck disable=SC2086
        RUN_ID="$stamp-$lib-$change" EXTRA_PATCH="$HERE/demo/$lib-$change.patch" \
            bash library_gate.sh "$lib" "$main" "$main+$change-change" $stages || rc=$?
        want=0; [ $change = harmless ] || want=1
        said=$([ $rc = 0 ] && echo "may be merged" || echo "stopped (status $rc)")
        if [ $rc = $want ]; then as="as expected"
        elif [ $rc = 3 ]; then as="because this machine is too noisy to decide. Close other programs and repeat"; ok=3
        else as="NOT as expected"; [ $ok = 3 ] || ok=1; fi
        lines+=("$lib, $change change: $said, $as. Dashboard: results/linux-$(uname -m)/$stamp-$lib-$change/report/dashboard.html")
    done
done
echo; echo "################ Result"; printf '%s\n' "${lines[@]}"
exit $ok
