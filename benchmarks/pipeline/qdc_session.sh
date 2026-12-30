#!/usr/bin/env bash
# One Qualcomm Device Cloud (QDC) session on a Linux IoT board (RB3 Gen 2, IQ-9075, RB5),
# in an order that keeps the most useful data if the free minutes run out:
#   1. check that our binaries start on the board (stops here if not)
#   2. one full benchmark pass
#   3. optional A/B check of two LoLa builds, interleaved ($AB_DIR)
#   4. further full passes
# Every result is copied to this machine as soon as its benchmark ends, because QDC cleans the
# board after the session. Nothing is committed or pushed, and results/qdc-*/ is git-ignored:
# QDC marks device information as confidential under its access agreement.
#
#   bash qdc_session.sh prep          before the session: check the local files (uses no minutes)
#   KEY=~/qdc.pem SESSION=203658 BOARD=rb3gen2 bash qdc_session.sh run
#
#   KEY       private key (.pem) downloaded when the session was created
#   SESSION   the number in "sa<number>.sa.svc.cluster.local" in the Connect dialog
#   BOARD     short name; results go to results/qdc-<BOARD>/
#   USER_NAME board user (default root; "ubuntu" on Ubuntu images). ssh asks for the password once;
#             the Connect dialog shows it.
#   PORT      local port of the tunnel (default 2222)
#   VIA       ssh (default) or adb, for a board that offers no ssh login. adb needs the "adb" program
#             here, ideally the version the Connect dialog names. ADB_PORT: local port (default 5038)
#   PASSES    full passes (default 3)        CPU_CORE  default: the fastest core of the board
#   BIN_DIR / IOX_BIN / COMM_WT / IOX_WT     default: the S-CORE 1.0 aarch64 builds, see README
#   LIB_DIR   folder with the toolchain's libstdc++.so.6 and libgcc_s.so.1, used only if the
#             board's own libraries are too old
#   AB_DIR    folder with two subfolders "a-<name>" (reference) and "b-<name>", each holding
#             lola_allocate_send_benchmark and its config/ folder
#   VERSIONS_DIR  folder with aarch64/<version>/ from "version_history.sh build aarch64": runs all
#             those releases ($VERSIONS, $ROUNDS) and skips the further full passes
#   GATE_BIN  folder with reference/, candidate/ and iceoryx2/ (set by board_run.sh): run the gate, the
#             load scenario and a profile instead of the full passes and the A/B check
#   HOST      address of the board without a QDC tunnel (default localhost), TARGET_NAME its results folder
#   DIRECT=1  no QDC tunnel: connect to USER_NAME@localhost:PORT as is (any other ssh board, tests)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
MODE="${1:-}"
BOARD="${BOARD:-board}"; USER_NAME="${USER_NAME:-root}"; PORT="${PORT:-2222}"; PASSES="${PASSES:-3}"
VIA="${VIA:-ssh}"; ADB_PORT="${ADB_PORT:-5038}"
export COMM_WT="${COMM_WT:-$HOME/score/communication-1.0}" IOX_WT="${IOX_WT:-$HOME/score/iceoryx2-1.0}"
BIN_DIR="${BIN_DIR:-$HOME/score/bench-bin/aarch64-linux-score1.0}"
export IOX_BIN="${IOX_BIN:-$IOX_WT/target/aarch64-unknown-linux-gnu/release/benchmark-publish-subscribe-api}"
LIB_DIR="${LIB_DIR:-}"; AB_DIR="${AB_DIR:-}"
CFG="score/mw/com/performance_benchmarks/api_microbenchmarks/config"
RDIR="${REMOTE_DIR:-/tmp/sdv-bench}"
LOLA_CHECK=lola_get_num_new_samples_available_benchmark
T0=$SECONDS
step() { echo; echo "=== [$(( (SECONDS-T0)/60 )) min] $*"; }
die()  { echo "STOP: $*" >&2; exit 1; }

prep() {
    local bad=0 f d n=0
    case "$VIA" in ssh) ;; adb) command -v adb >/dev/null || { echo "adb is not installed here"; bad=1; } ;; *) die "VIA must be ssh or adb" ;; esac
    for f in "$BIN_DIR"/lola_*_benchmark "$IOX_BIN" ${AB_DIR:+"$AB_DIR"/[ab]-*/lola_allocate_send_benchmark}; do
        # ELF e_machine at offset 18: 0xb7 = aarch64
        if [ ! -x "$f" ]; then echo "missing or not executable: $f"; bad=1
        elif [ "${DIRECT:-0}" != 1 ] && [ "$(od -An -tx1 -j18 -N1 "$f" | tr -d ' ')" != b7 ]; then
            echo "not an aarch64 binary: $f"; bad=1
        fi
    done
    [ -f "$COMM_WT/$CFG/mw_com_config.json" ] || { echo "missing LoLa config: $COMM_WT/$CFG"; bad=1; }
    if [ -n "$AB_DIR" ]; then
        for d in "$AB_DIR"/[ab]-*; do n=$((n+1)); [ -d "$d/config" ] || { echo "missing $d/config"; bad=1; }; done
        [ "$n" = 2 ] || { echo "AB_DIR needs exactly one a-* and one b-* folder"; bad=1; }
    elif [ -z "${GATE_BIN:-}" ]; then echo "note: AB_DIR not set, the A/B check will be skipped"; fi
    if [ -n "${GATE_BIN:-}" ]; then
        for f in candidate/lola_allocate_send_benchmark reference/scenario_lola iceoryx2/scenario-iceoryx2 iceoryx2/$(basename "$IOX_BIN")-profile; do
            [ -x "$GATE_BIN/$f" ] || { echo "missing: $GATE_BIN/$f"; bad=1; }
        done
    fi
    [ -z "${VERSIONS_DIR:-}" ] || compgen -G "$VERSIONS_DIR/aarch64/*/REVISION" >/dev/null || { echo "no releases in $VERSIONS_DIR/aarch64"; bad=1; }
    [ -z "$LIB_DIR" ] || [ -f "$LIB_DIR/libstdc++.so.6" ] || { echo "missing $LIB_DIR/libstdc++.so.6"; bad=1; }
    [ -n "$LIB_DIR" ] || echo "note: LIB_DIR not set, the board must have a new enough libstdc++"
    [ "$bad" = 0 ] || die "fix the files above before you start a session"
    echo "Local files are ready."
}

run_session() {
    local ctl; ctl="$(mktemp -d /tmp/qdc.XXXXXX)"
    export SSH_OPTS="-o Port=$PORT -o ControlPath=$ctl/board -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ServerAliveInterval=20"
    export TARGET="$USER_NAME@${HOST:-localhost}" TARGET_NAME="${TARGET_NAME:-qdc-$BOARD}" REMOTE_DIR="$RDIR"
    [ "$VIA" = ssh ] || export TARGET=adb ANDROID_ADB_SERVER_PORT="$ADB_PORT"
    trap '[ "$VIA" != ssh ] || ssh $SSH_OPTS -O exit "$TARGET" 2>/dev/null || true
          [ ! -S "'"$ctl"'/tunnel" ] || ssh -o ControlPath="'"$ctl"'/tunnel" -O exit sshtunnel@ssh.qdc.qualcomm.com 2>/dev/null || true
          rm -rf "'"$ctl"'"' EXIT
    # command on the board / copy local files or folders into a board folder
    if [ "$VIA" = ssh ]; then
        b() { ssh $SSH_OPTS "$TARGET" "$1"; }
        put() { local to="${*: -1}"; scp -q -r $SSH_OPTS "${@:1:$#-1}" "$TARGET:$to/"; }
        get() { scp -q $SSH_OPTS "$TARGET:$1" "$2/"; }
    else
        b() { adb shell "$1" < /dev/null; }
        put() { local to="${*: -1}"; adb push "${@:1:$#-1}" "$to/" > /dev/null; }
        get() { adb pull "$1" "$2/" > /dev/null; }
    fi

    step "connect"
    if [ "${DIRECT:-0}" != 1 ]; then
        [ -f "${KEY:-}" ] || die "KEY must be the .pem file of this session"
        [ -n "${SESSION:-}" ] || die "SESSION is not set (the number after 'sa' in the Connect dialog)"
        # ssh refuses keys that others can read; files on /mnt/c always look that way
        install -m 600 "$KEY" "$ctl/key"
        ssh -i "$ctl/key" -M -S "$ctl/tunnel" -f -N -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=accept-new \
            -L "$PORT:sa${SESSION#sa}.sa.svc.cluster.local:22" \
            -L "$ADB_PORT:sa${SESSION#sa}.sa.svc.cluster.local:5037" sshtunnel@ssh.qdc.qualcomm.com \
            || die "the QDC tunnel did not open: check KEY and SESSION, and that the session is running"
    fi
    if [ "$VIA" = ssh ]; then
        ssh $SSH_OPTS -M -f -N "$TARGET" || die "could not log in as $USER_NAME: check USER_NAME and the password, or try VIA=adb"
    else
        adb devices
        [ "$(b 'echo ok' | tr -d '\r')" = ok ] || die "adb does not reach the board"
    fi

    local id root; id="$(date +%Y%m%d-%H%M%S)"; root="$HERE/results/$TARGET_NAME/$id"; mkdir -p "$root"
    step "board check"
    b 'uname -a; cat /etc/os-release 2>/dev/null; (ldd --version 2>&1 || true) | head -1; grep -E "CPU part" /proc/cpuinfo | sort | uniq -c
       for c in /sys/devices/system/cpu/cpu[0-9]*; do echo "$(basename $c) max_khz=$(cat $c/cpufreq/cpuinfo_max_freq 2>/dev/null) governor=$(cat $c/cpufreq/scaling_governor 2>/dev/null)"; done
       df -h /dev/shm /tmp; free -m; cat /proc/loadavg' > "$root/board-info.txt" 2>&1 || true
    cat "$root/board-info.txt"
    if [ -z "${CPU_CORE:-}" ]; then   # big.LITTLE: a fixed core number could be a slow one
        CPU_CORE="$(sed -n 's/^cpu\([0-9]*\) max_khz=\([0-9][0-9]*\) .*/\2 \1/p' "$root/board-info.txt" | sort -n -k1,1 -k2,2 | tail -1 | cut -d' ' -f2)"
        CPU_CORE="${CPU_CORE:-$(( $(b nproc) - 1 ))}"
    fi
    export CPU_CORE
    echo "using core $CPU_CORE"
    if b "echo performance > /sys/devices/system/cpu/cpu$CPU_CORE/cpufreq/scaling_governor" 2>/dev/null; then
        echo "governor of core $CPU_CORE set to performance" | tee -a "$root/board-info.txt"
    else echo "could not set the performance governor: expect more noise" | tee -a "$root/board-info.txt"; fi

    b "mkdir -p $RDIR/lib $RDIR/$(dirname "$CFG")"
    put "$BIN_DIR/$LOLA_CHECK" "$IOX_BIN" "$RDIR"
    put "$COMM_WT/$CFG" "$RDIR/$(dirname "$CFG")"
    smoke() { b "cd $RDIR && ${REMOTE_ENV:+env $REMOTE_ENV }taskset -c $CPU_CORE ./$LOLA_CHECK --benchmark_min_time=0.01s &&
                 ${REMOTE_ENV:+env $REMOTE_ENV }./$(basename "$IOX_BIN") --bench-ipc -i 1000 -p 64 --cpu-core $CPU_CORE" > "$root/smoke.log" 2>&1; }
    export REMOTE_ENV=""
    if ! smoke; then
        tail -5 "$root/smoke.log"
        [ -n "$LIB_DIR" ] || die "the binaries do not run on this board (see $root/smoke.log). End the session to save minutes."
        echo "retry with the toolchain's own libraries"
        put "$LIB_DIR"/libstdc++.so.6 "$LIB_DIR"/libgcc_s.so.1 "$RDIR/lib"
        REMOTE_ENV="LD_LIBRARY_PATH=$RDIR/lib"
        smoke || { tail -20 "$root/smoke.log"; die "the binaries do not run on this board (see $root/smoke.log). End the session to save minutes."; }
    fi
    echo "both libraries run on the board"

    pass() { step "full pass $1 of $PASSES"
             RUN_ID="$id-p$1" OUT="$root/p$1" LOLA_BIN_DIR="$BIN_DIR" bash "$HERE/run_benchmarks.sh"
             python3 "$HERE/normalize.py" "$root/p$1" --out "$root/p$1/normalized.json"
             python3 "$HERE/compare_libraries.py" "$root/p$1/normalized.json" --out "$root/p$1/comparison.md" >/dev/null; }
    if [ -n "${GATE_BIN:-}" ]; then gate_session "$root"; return; fi
    pass 1
    if [ -n "$AB_DIR" ]; then
        local r d v pairs=()
        for r in 1 2 3; do
            step "A/B round $r of 3"
            for d in "$AB_DIR"/a-* "$AB_DIR"/b-*; do
                v="$(basename "$d")"
                RUN_ID="$id-ab-r$r-$v" OUT="$root/ab-r$r-$v" LOLA_BIN_DIR="$d" LOLA_CONFIG_DIR="$d/config" REMOTE_DIR="$RDIR/$v" \
                    SKIP_ICEORYX=1 LOLA_BENCHMARKS=lola_allocate_send_benchmark bash "$HERE/run_benchmarks.sh"
                python3 "$HERE/normalize.py" "$root/ab-r$r-$v" --out "$root/ab-r$r-$v/normalized.json"
            done
            pairs+=(--pair "$root/ab-r$r-$(basename "$AB_DIR"/a-*)/normalized.json" "$root/ab-r$r-$(basename "$AB_DIR"/b-*)/normalized.json")
        done
        python3 "$HERE/compare_versions.py" "${pairs[@]}" --thresholds "$HERE/baseline/thresholds.json" --md-out "$root/ab-report.md" || true
    fi
    if [ -n "${VERSIONS_DIR:-}" ]; then
        step "LoLa releases, interleaved"
        ARCH=aarch64 BIN_ROOT="$VERSIONS_DIR" RUN_ID="$id-versions" OUT="$root/versions" bash "$HERE/version_history.sh" run
        PASSES=1
    fi
    local p; for p in $(seq 2 "$PASSES"); do pass "$p"; done
    step "done. Results are in $root. End the session in the QDC page now to save your minutes."
}

gate_session() {  # results folder. Uses b, put and get of run_session
    local root="$1" rc=0 run="cd $RDIR && ${REMOTE_ENV:+env $REMOTE_ENV }" n
    CONF="$(python3 "$HERE/config.py" env)"; eval "$CONF"
    step "gate: reference, control and candidate, $ROUNDS rounds"
    RUN_ID="$(basename "$root")" OUT="$root" REF_LOLA="$GATE_BIN/reference" CAND_LOLA="$GATE_BIN/candidate" \
        bash "$HERE/ab_run.sh" || rc=$?
    [ "$rc" != 2 ] || echo "WARNING: the gate run did not finish, see the logs in $root"
    case " ${SKIP:-} " in *" scenario "*) ;; *)
        step "load scenario, about $(( SCENARIO_ROUNDS * $(echo $SCENARIO_CASES | wc -w) * 2 * (SCENARIO_DURATION + 4) / 60 )) minutes"
        b "rm -rf $RDIR/scenario; mkdir -p $RDIR/scenario/lola"
        put "$HERE/../vehicle-scenario/run_scenario.sh" "$GATE_BIN/iceoryx2/scenario-iceoryx2" "$GATE_BIN/reference/scenario_lola" "$RDIR/scenario"
        put "$HERE"/../vehicle-scenario/lola/{mw_com_config,logging}.json "$RDIR/scenario/lola"
        if b "$run env DURATION=$SCENARIO_DURATION ROUNDS=$SCENARIO_ROUNDS IOX_BIN=$RDIR/scenario/scenario-iceoryx2 LOLA_BIN=$RDIR/scenario/scenario_lola \
                sh scenario/run_scenario.sh $RDIR/scenario/out $SCENARIO_CASES && tar czf scenario.tgz -C scenario/out ."; then
            mkdir -p "$root/scenario-records" "$root/scenario"
            get "$RDIR/scenario.tgz" "$root/scenario-records"
            tar -xzf "$root/scenario-records/scenario.tgz" -C "$root/scenario-records"
            python3 "$HERE/../vehicle-scenario/analyze.py" "$root/scenario-records" > /dev/null
            cp "$root"/scenario-records/{results.json,report.md,info.txt} "$root/scenario/"
        else echo "WARNING: the load scenario failed on the board"; fi ;;
    esac
    case " ${SKIP:-} " in *" profile "*) ;; *)
        if b "command -v perf >/dev/null"; then
            step "profile"
            mkdir -p "$root/profile"
            b "echo 1 > /proc/sys/kernel/perf_event_paranoid" 2>/dev/null || true
            put "$GATE_BIN/iceoryx2/$(basename "$IOX_BIN")-profile" "$RDIR"
            local args="--benchmark_filter=$PROFILE_LOLA_FILTER --benchmark_min_time=${PROFILE_LOLA_SECONDS}s --benchmark_repetitions=1"
            for n in "lola-reference|reference|lola_allocate_send_benchmark $args" "lola-candidate|candidate|lola_allocate_send_benchmark $args" \
                     "iceoryx2|.|$(basename "$IOX_BIN")-profile --bench-ipc -i $PROFILE_IOX_ITERS -p $PROFILE_IOX_PAYLOAD --cpu-core $CPU_CORE"; do
                local name="${n%%|*}" rest="${n#*|}"
                if b "$run true; cd $RDIR/${rest%%|*} && ${REMOTE_ENV:+env $REMOTE_ENV }perf record -q -e cpu-clock:u -F $PROFILE_HZ --call-graph fp -o $RDIR/perf.data -- \
                        taskset -c $CPU_CORE ./${rest#*|} >/dev/null 2>&1; perf script -i $RDIR/perf.data -F comm,tid,time,event,ip,sym,dso 2>/dev/null" \
                        | python3 "$HERE/flamegraph.py" fold --out "$root/profile/$name.folded"; then
                    python3 "$HERE/flamegraph.py" svg "$root/profile/$name.folded" --title "$name on $TARGET_NAME" --out "$root/profile/$name.svg"
                else echo "WARNING: no profile of $name"; fi
            done
        else echo "note: the board has no perf, so there is no profile"; fi ;;
    esac
    step "done. Results are in $root. End a cloud session now to save your minutes."
}

case "$MODE" in
    prep) prep ;;
    run)  prep; run_session ;;
    *)    awk 'NR>1 && !/^#/{exit} NR>1' "$0"; exit 2 ;;
esac
