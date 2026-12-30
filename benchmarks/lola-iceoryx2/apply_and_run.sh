#!/usr/bin/env bash
# Apply the benchmark patches on top of the latest upstream main in NEW git worktrees,
# then build and run them. Your existing checkouts and their branches are not changed.
#
# Usage (in WSL):
#   bash apply_and_run.sh [patch_dir]
# patch_dir defaults to the folder this script is in (it must contain patches/communication and patches/iceoryx2).
#
# Optional environment variables:
#   COMM_REPO  (default ~/score/communication)   ICEORYX_REPO (default ~/score/iceoryx2)
#   CPU_CORE   (default 2)                       SKIP_LOLA=1 / SKIP_ICEORYX=1 to run only one side
set -euo pipefail

PATCH_DIR="$(cd "${1:-$(dirname "$0")}" && pwd)"
COMM_REPO="${COMM_REPO:-$HOME/score/communication}"
ICEORYX_REPO="${ICEORYX_REPO:-$HOME/score/iceoryx2}"
CPU_CORE="${CPU_CORE:-2}"
LOG_DIR="$PATCH_DIR/results-$(date +%Y%m%d-%H%M)"
mkdir -p "$LOG_DIR"

# A GIT_DIR/GIT_WORK_TREE left in the shell environment (or a stray .git file in the current folder)
# makes every git command fail with "not a git repository". Clear them and start from a neutral folder.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY
cd /tmp
if ! git config --global user.email >/dev/null || ! git config --global user.name >/dev/null; then
    echo "Set your git identity first (use the email of your Eclipse account):"
    echo '  git config --global user.name  "Your Name"'
    echo '  git config --global user.email "you@example.com"'
    exit 1
fi
echo "Commits will be authored as: $(git config --global user.name) <$(git config --global user.email)>"

prepare_worktree() {  # repo upstream_url worktree branch patches
    local repo="$1" url="$2" wt="$3" branch="$4" patches="$5"
    cd "$repo"
    git fetch "$url" main
    local base
    base="$(git rev-parse FETCH_HEAD)"
    if [ -e "$wt" ]; then echo "$wt already exists - remove it (git worktree remove $wt) or rename it first"; exit 1; fi
    git worktree add -b "$branch" "$wt" "$base"
    cd "$wt"
    git am --keep-non-patch "$patches"/*.patch
    # Make you the author of the commits (Eclipse checks the author email against your ECA).
    git rebase --exec 'git commit --amend --no-edit --reset-author' "$base"
    git log --oneline -5
}

if [ "${SKIP_LOLA:-0}" != "1" ]; then
    echo "=== communication (LoLa) ==="
    WT="${COMM_REPO}-pr"
    prepare_worktree "$COMM_REPO" https://github.com/eclipse-score/communication.git "$WT" \
        bench/lola-api-microbenchmarks "$PATCH_DIR/patches/communication"
    cd "$WT"
    BASE=//score/mw/com/performance_benchmarks/api_microbenchmarks
    bazel run //:format.check 2>&1 | tee "$LOG_DIR/lola_format_check.log" || echo "format.check reported issues (see log)"
    bazel run //:copyright.check 2>&1 | tee "$LOG_DIR/lola_copyright_check.log" || echo "copyright.check reported issues (see log)"
    for T in lola_set_receive_handler_benchmark lola_event_latency_benchmark lola_method_call_benchmark; do
        bazel build -c opt "$BASE:$T" 2>&1 | tee "$LOG_DIR/${T}_build.log"
        taskset -c "$CPU_CORE" "bazel-bin/score/mw/com/performance_benchmarks/api_microbenchmarks/$T" 2>&1 | tee "$LOG_DIR/${T}_run.log"
    done
fi

if [ "${SKIP_ICEORYX:-0}" != "1" ]; then
    echo "=== iceoryx2 ==="
    WT="${ICEORYX_REPO}-pr"
    prepare_worktree "$ICEORYX_REPO" https://github.com/eclipse-iceoryx/iceoryx2.git "$WT" \
        iox2-ISSUE-publish-subscribe-api-benchmark "$PATCH_DIR/patches/iceoryx2"
    cd "$WT"
    cargo fmt -p benchmark-publish-subscribe-api --check
    cargo clippy --release -p benchmark-publish-subscribe-api 2>&1 | tee "$LOG_DIR/iox2_clippy.log"
    cargo build --release -p benchmark-publish-subscribe-api
    for P in 64 4096 5242880; do
        rm -rf /tmp/iceoryx2 /dev/shm/iox2_* 2>/dev/null || true
        ./target/release/benchmark-publish-subscribe-api --bench-all -i 1000000 -p "$P" --cpu-core "$CPU_CORE" \
            2>&1 | tee "$LOG_DIR/iox2_api_p${P}.log"
    done
    if command -v bazel >/dev/null; then
        bazel build //benchmarks/publish-subscribe-api:benchmark-publish-subscribe-api 2>&1 | tee "$LOG_DIR/iox2_bazel_build.log" \
            || echo "Bazel build of the iceoryx2 benchmark failed (see log)"
    fi
fi

echo "Done. Logs are in $LOG_DIR"
