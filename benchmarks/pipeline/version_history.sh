#!/usr/bin/env bash
# Run the same LoLa benchmarks on several releases of eclipse-score/communication.
#
#   bash version_history.sh build [x86_64|aarch64]    build every release with one compiler (GCC 12.2)
#   bash version_history.sh run                       run them interleaved and write the trend report
#
# The benchmark source, its BUILD file and its config come from $BENCH_REF for every release, so only
# the library (and its own dependencies) changes. A release that does not build is reported and skipped.
# The S-CORE GCC toolchain compiled without -O2, even with "-c opt", until communication commit 0af797bb
# (Sep 2026). $COPTS therefore gives every release the flags of the newer ones; each FLAGS file records
# what the compiler really got.
#
# Environment (all optional):
#   VERSIONS   communication tags, oldest first. The default is the tag each S-CORE release uses
#              (S-CORE 0.6, 0.7, 0.8, 0.9, 0.10 and 1.0) and the newest release
#   COMM_REPO  clone with all tags (default ~/score/communication)
#   WT_ROOT    where the worktrees go (default ~/score/communication-versions)
#   BIN_ROOT   where the binaries go (default ~/score/bench-bin/versions)
#   COPTS      compiler flags for every release
#   ROUNDS     default 3; every second round runs in reverse order, so drift hits all versions alike
#   For a board: ARCH=aarch64 and the TARGET, SSH_OPTS, ... of run_benchmarks.sh
set -euo pipefail
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY
HERE="$(cd "$(dirname "$0")" && pwd)"
VERSIONS="${VERSIONS:-v0.1.3 v0.2.1 v0.3.0 v0.4.0 v0.6.0 v0.7.0 v0.8.0}"
BENCH_REF="${BENCH_REF:-v0.7.0}"
COMM_REPO="${COMM_REPO:-$HOME/score/communication}"
WT_ROOT="${WT_ROOT:-$HOME/score/communication-versions}"
BIN_ROOT="${BIN_ROOT:-$HOME/score/bench-bin/versions}"
BENCHMARKS="lola_allocate_send_benchmark lola_get_new_samples_benchmark lola_get_num_new_samples_available_benchmark"
COPTS="${COPTS:--O2 -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=2 -Wno-error}"
PKG=score/mw/com/performance_benchmarks/api_microbenchmarks

build() {
    local arch="${1:-x86_64}" v wt out b targets="" failed="" copts=""
    for b in $COPTS; do copts="$copts --copt=$b"; done
    for b in $BENCHMARKS; do targets="$targets //$PKG:$b"; done
    for v in $VERSIONS; do
        echo "=== build $v for $arch"
        wt="$WT_ROOT/$v"; out="$BIN_ROOT/$arch/$v"
        [ -d "$wt" ] || git -C "$COMM_REPO" worktree add --detach "$wt" "$v"
        rm -rf "${wt:?}/$PKG"
        git -C "$COMM_REPO" archive "$BENCH_REF" "$PKG" | tar -x -C "$wt"
        # up to v0.1.3 the logging library was a module of its own
        if grep -q '@score_logging//score/mw/log"' "$wt/score/mw/com/BUILD"; then
            sed -i 's#@score_baselibs//score/mw/log"#@score_logging//score/mw/log"#' "$wt/$PKG/BUILD"
        fi
        local config=""
        if grep -q "^common:linux_${arch}_score_gcc_12_2_0_posix" "$wt/.bazelrc"; then
            config="--config=linux_${arch}_score_gcc_12_2_0_posix"
        elif [ "$arch" != x86_64 ] || ! grep -q "gcc_toolchain//:host_gcc_12" "$wt/.bazelrc"; then
            echo "SKIPPED $v: no GCC 12 toolchain for $arch"; failed="$failed $v"; continue
        fi
        # shellcheck disable=SC2086
        if ! (cd "$wt" && bazel build -c opt $config $copts $targets); then
            echo "FAILED $v"; failed="$failed $v"; continue
        fi
        mkdir -p "$out/$PKG"
        for b in $BENCHMARKS; do install -m 755 "$wt/bazel-bin/$PKG/$b" "$out/$b"; done
        rm -rf "${out:?}/$PKG/config"; cp -r "$wt/$PKG/config" "$out/$PKG/config"
        # shellcheck disable=SC2086
        (cd "$wt" && bazel aquery -c opt $config $copts "mnemonic(CppCompile, //$PKG:lola_interface)" 2>/dev/null) \
            | grep -oE -- '-(O[0-3s]|DNDEBUG|U_FORTIFY_SOURCE|D_FORTIFY_SOURCE=[0-9]|flto|g[0-3]?|march=[^ ]*|std=[^ ]*)( |$)' \
            | tr -d ' ' > "$out/FLAGS" || true
        echo "flags of $v: $(tr '\n' ' ' < "$out/FLAGS")"
        git -C "$wt" rev-parse HEAD > "$out/REVISION"
    done
    echo "Binaries are in $BIN_ROOT/$arch.${failed:+ Not built:$failed}"
}

run() {
    local arch="${ARCH:-x86_64}" id root r v list args=() have=""
    for v in $VERSIONS; do
        if [ -f "$BIN_ROOT/$arch/$v/REVISION" ]; then have="$have $v"; else echo "not built, left out: $v"; fi
    done
    [ -n "$have" ] || { echo "nothing to run in $BIN_ROOT/$arch" >&2; exit 1; }
    id="${RUN_ID:-versions-$(date +%Y%m%d-%H%M%S)}"
    root="${OUT:-$HERE/results/${TARGET_NAME:-wsl2-x86_64}/$id}"
    mkdir -p "$root"; root="$(cd "$root" && pwd)"
    for r in $(seq 1 "${ROUNDS:-3}"); do
        list="$have"
        [ $((r % 2)) = 1 ] || list="$(printf '%s\n' $have | tac)"
        for v in $list; do
            echo "=== round $r of ${ROUNDS:-3}: $v"
            local dir="$BIN_ROOT/$arch/$v"
            RUN_ID="$id-r$r-$v" OUT="$root/r$r/$v" SKIP_ICEORYX=1 LOLA_BENCHMARKS="$BENCHMARKS" \
                LOLA_BIN_DIR="$dir" LOLA_CWD="$dir" LOLA_CONFIG_DIR="$dir/$PKG/config" \
                REMOTE_DIR="${REMOTE_DIR:-/tmp/sdv-bench}/$v" bash "$HERE/run_benchmarks.sh"
            python3 "$HERE/normalize.py" "$root/r$r/$v" --out "$root/r$r/$v/normalized.json"
        done
    done
    for v in $have; do args+=(--version "$v" "$root"/r*/"$v"/normalized.json); done
    python3 "$HERE/version_trend.py" "${args[@]}" --thresholds "$HERE/baseline/thresholds.json" --md-out "$root/trend.md"
}

case "${1:-}" in
    build) build "${2:-x86_64}" ;;
    run)   run ;;
    *)     sed -n '2,24p' "$0"; exit 2 ;;
esac
