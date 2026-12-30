#!/usr/bin/env bash
# Check out one version of a library.
#
#   bash checkout.sh <URL or local clone> <tag|commit>[+suffix] <new dir>
#
# EXTRA_PATCH=<file> is applied on top. The suffix only names that variant: <commit>+slow.
set -euo pipefail
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY
SRC="${1:?repository}" REV="${2:?version}" DIR="${3:?dir}"
REV="${REV%%+*}"
trap 'rc=$?; [ $rc = 0 ] || rm -rf "${DIR:?}"' EXIT      # no half-made checkout for the next run
if [ -d "$SRC" ]; then
    git clone -q --shared --no-checkout "$SRC" "$DIR"
    git -C "$DIR" checkout -q --detach "$(git -C "$SRC" rev-parse --verify --end-of-options "$REV^{commit}")"
else
    git init -q "$DIR"
    git -C "$DIR" fetch -q --depth 1 "$SRC" "$REV"
    git -C "$DIR" checkout -q FETCH_HEAD
fi
[ -z "${EXTRA_PATCH:-}" ] || git -C "$DIR" apply "$EXTRA_PATCH"
