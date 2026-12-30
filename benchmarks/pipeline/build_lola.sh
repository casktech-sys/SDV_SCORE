#!/usr/bin/env bash
# Build the LoLa benchmarks and the LoLa side of the vehicle scenario for one release.
#
#   bash build_lola.sh <tag or commit> <x86_64|aarch64|qnx-x86_64|qnx-aarch64> <output dir>
#
# Needs git, bazel (bazelisk) and network access. aarch64 is cross-compiled on an x86_64 machine with
# the S-CORE GCC 12.2 toolchain. qnx-* uses the QNX 8.0 toolchain and needs a QNX account, see QNX.md.
# The output folder can be used as REF_LOLA or CAND_LOLA in ab_run.sh.
#   SCENARIO=0  leave out the vehicle scenario (only the reference needs it)
#   SOURCE      repository to build from, a URL or a local clone (default: the S-CORE one)
#   EXTRA_PATCH a patch to put on top; <tag or commit> may then carry a suffix, <commit>+slow
#   WORK   folder for the checkouts (default /tmp/lola-build)
set -euo pipefail
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY
TAG="${1:?communication tag}" ARCH="${2:?x86_64 or aarch64}" DEST="${3:?output dir}"
HERE="$(cd "$(dirname "$0")" && pwd)"; BENCH="$(dirname "$HERE")"
CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"
WT="${WORK:-/tmp/lola-build}/$TAG"
PERF=score/mw/com/performance_benchmarks PKG=score/mw/com/performance_benchmarks/api_microbenchmarks
mkdir -p "$DEST/$PKG" "$(dirname "$WT")"; DEST="$(cd "$DEST" && pwd)"

if [ ! -d "$WT" ]; then
    bash "$HERE/checkout.sh" "${SOURCE:-https://github.com/eclipse-score/communication.git}" "$TAG" "$WT"
    git -C "$WT" apply "$BENCH"/lola-iceoryx2/patches/communication/*.patch
    mkdir -p "$WT/$PERF/vehicle_scenario"
    cp "$BENCH"/vehicle-scenario/lola/{BUILD,scenario_lola.cpp} "$WT/$PERF/vehicle_scenario/"
fi
case "$ARCH" in
    qnx-x86_64) BAZEL_CONFIG=qnx_x86_64 ;;
    qnx-aarch64) BAZEL_CONFIG=qnx_arm64 ;;
    *) BAZEL_CONFIG="linux_${ARCH}_score_gcc_12_2_0_posix" ;;
esac
cd "$WT"
targets=(); [ "${SCENARIO:-1}" = 0 ] || targets+=("//$PERF/vehicle_scenario:scenario_lola")
for b in $LOLA_BENCHMARKS; do targets+=("//$PKG:$b"); done
# shellcheck disable=SC2086
bazel build --noshow_progress -c opt "--config=$BAZEL_CONFIG" $LOLA_BUILD_ARGS "${targets[@]}"
for b in $LOLA_BENCHMARKS; do install -m 755 "bazel-bin/$PKG/$b" "$DEST/$b"; done
[ "${SCENARIO:-1}" = 0 ] || install -m 755 "bazel-bin/$PERF/vehicle_scenario/scenario_lola" "$DEST/scenario_lola"
cp -r "$PKG/config" "$DEST/$PKG/"
# the compiler's own C++ runtime, for boards with an older one
LIBSTD="$(find -L "$(bazel info output_base)/external" -name libstdc++.so.6 -path "*${ARCH}*" 2>/dev/null | head -1 || true)"
if [ -n "$LIBSTD" ]; then
    mkdir -p "$DEST/../lib"
    cp -Lf "$LIBSTD" "$DEST/../lib/"
    LIBGCC="$(find -L "$(dirname "$LIBSTD")/.." -name libgcc_s.so.1 2>/dev/null | head -1 || true)"
    [ -z "$LIBGCC" ] || cp -Lf "$LIBGCC" "$DEST/../lib/"
fi
git rev-parse HEAD > "$DEST/REVISION"
echo "LoLa $TAG for $ARCH is in $DEST"
