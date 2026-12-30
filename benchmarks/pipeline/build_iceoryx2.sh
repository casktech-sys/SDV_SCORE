#!/usr/bin/env bash
# Build the iceoryx2 benchmark (measuring and profiling binary) and the iceoryx2 side of the scenario.
#
#   bash build_iceoryx2.sh <output dir>       version: reference.iceoryx2 in config.toml
#
# Needs git, cargo and libclang (Ubuntu: apt install libclang-dev).  WORK: checkout folder
set -euo pipefail
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY
DEST="${1:?output dir}"; mkdir -p "$DEST"; DEST="$(cd "$DEST" && pwd)"
HERE="$(cd "$(dirname "$0")" && pwd)"; BENCH="$(dirname "$HERE")"
CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"
WT="${WORK:-/tmp/iceoryx2-build}/$REF_IOX"; mkdir -p "$(dirname "$WT")"
PATCHES="$BENCH/lola-iceoryx2/patches/iceoryx2-$REF_IOX"
[ -d "$PATCHES" ] || { echo "no benchmark patch for iceoryx2 $REF_IOX in $BENCH/lola-iceoryx2/patches" >&2; exit 2; }
if [ ! -d "$WT" ]; then
    git clone -q --depth 1 -b "$REF_IOX" https://github.com/eclipse-iceoryx/iceoryx2.git "$WT"
    git -C "$WT" apply "$PATCHES"/*.patch
fi
B=benchmark-publish-subscribe-api
cd "$WT"
cargo build --release -p $B
install -m 755 "target/release/$B" "$DEST/$B"
CARGO_PROFILE_RELEASE_STRIP=false RUSTFLAGS="-C force-frame-pointers=yes" \
    cargo build --release -p $B --target-dir target-prof
install -m 755 "target-prof/release/$B" "$DEST/$B-profile"
cd "$BENCH/vehicle-scenario/iceoryx2"
cargo build --release --target-dir "$(dirname "$WT")/scenario-target"
install -m 755 "$(dirname "$WT")/scenario-target/release/scenario-iceoryx2" "$DEST/scenario-iceoryx2"
echo "iceoryx2 $REF_IOX is in $DEST"
