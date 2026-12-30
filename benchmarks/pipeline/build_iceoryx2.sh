#!/usr/bin/env bash
# Build the iceoryx2 benchmark (measuring and profiling binary) and the iceoryx2 side of the scenario.
#
#   bash build_iceoryx2.sh <output dir> [aarch64]      version: $IOX_VERSION, default
#                                                    reference.iceoryx2 in config.toml
#
# With "aarch64" on an x86_64 machine it cross-compiles for an Arm64 board (zig_tools.py fetches the linker).
# Needs git, cargo and libclang (Ubuntu: apt install libclang-dev).
#   SCENARIO=0        without the scenario    SCENARIO=current  the scenario on this version of iceoryx2
#                     (0.11 and newer) instead of the 0.5.0 of S-CORE 1.0
#   PROFILE=0         without the profiling binary
#   SOURCE, EXTRA_PATCH, WORK   as in build_lola.sh
set -euo pipefail
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY
ARCH="${2:-$(uname -m)}"
DEST="${1:?output dir}"; mkdir -p "$DEST"; DEST="$(cd "$DEST" && pwd)"
HERE="$(cd "$(dirname "$0")" && pwd)"; BENCH="$(dirname "$HERE")"
CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"
VERSION="${IOX_VERSION:-$REF_IOX}"
WT="${WORK:-/tmp/iceoryx2-build}/$VERSION"; mkdir -p "$(dirname "$WT")"
PATCHES="$BENCH/lola-iceoryx2/patches/iceoryx2-$VERSION"
[ -d "$PATCHES" ] || PATCHES="$BENCH/lola-iceoryx2/patches/iceoryx2"      # made for main, fits 0.11 and newer
if [ ! -d "$WT" ]; then
    bash "$HERE/checkout.sh" "${SOURCE:-https://github.com/eclipse-iceoryx/iceoryx2.git}" "$VERSION" "$WT"
    git -C "$WT" apply --exclude='doc/*' --exclude=Cargo.lock "$PATCHES"/*.patch     # both change with every release
fi
B=benchmark-publish-subscribe-api
BUILD=(cargo build --release); REL=release
if [ "$ARCH" != "$(uname -m)" ]; then
    T="$ARCH-unknown-linux-gnu"
    rustup target add "$T"
    TOOLS="$(python3 "$HERE/zig_tools.py" "$(dirname "$WT")/zig")"
    export PATH="$TOOLS:$PATH"
    BUILD=(cargo zigbuild --release --target "$T.2.31"); REL="$T/release"
fi
if [ -z "${LIBCLANG_PATH:-}" ]; then   # also found when it was unpacked without root
    LIB="$(find /usr/lib "$HOME/.local" -name 'libclang*.so*' 2>/dev/null | sort -V | tail -1 || true)"
    [ -z "$LIB" ] || export LIBCLANG_PATH="$(dirname "$LIB")"
fi
cd "$WT"
"${BUILD[@]}" -p $B
install -m 755 "target/$REL/$B" "$DEST/$B"
if [ "${PROFILE:-1}" != 0 ]; then
    CARGO_PROFILE_RELEASE_STRIP=false RUSTFLAGS="-C force-frame-pointers=yes" "${BUILD[@]}" -p $B --target-dir target-prof
    install -m 755 "target-prof/$REL/$B" "$DEST/$B-profile"
fi
git rev-parse HEAD > "$DEST/REVISION"
if [ "${SCENARIO:-1}" = 0 ]; then echo "iceoryx2 $VERSION for $ARCH is in $DEST"; exit 0; fi
SCEN="$BENCH/vehicle-scenario/iceoryx2"
if [ "${SCENARIO:-1}" = current ]; then     # same program, with the names of the newer API
    SCEN="$WT.scenario"; rm -rf "${SCEN:?}"; cp -r "$BENCH/vehicle-scenario/iceoryx2" "$SCEN"; rm -f "$SCEN/Cargo.lock"
    sed -i "s#^iceoryx2 = .*#iceoryx2 = { path = \"$WT/iceoryx2\" }#" "$SCEN/Cargo.toml"
    sed -i -f "$BENCH/vehicle-scenario/iceoryx2/current-api.sed" "$SCEN/src/main.rs"
fi
cd "$SCEN"
"${BUILD[@]}" --target-dir "$(dirname "$WT")/scenario-target"
install -m 755 "$(dirname "$WT")/scenario-target/$REL/scenario-iceoryx2" "$DEST/scenario-iceoryx2"
echo "iceoryx2 $VERSION for $ARCH is in $DEST"
