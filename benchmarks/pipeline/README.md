# Benchmark pipeline: LoLa and iceoryx2 regression detection

This folder turns real runs of the LoLa (S-CORE `mw::com`) and iceoryx2 API benchmarks from
[`../lola-iceoryx2`](../lola-iceoryx2) into one normalized JSON format, keeps a history of runs,
compares each run with a baseline of the same target and flags regressions, and prints a LoLa vs
iceoryx2 table. It runs on this machine, on a board over ssh or adb, or under qemu.
Python 3 standard library only.

**Start here:** [`GETTING_STARTED.md`](GETTING_STARTED.md) goes from an empty machine to the dashboard,
[`EXTENDING.md`](EXTENDING.md) adds a benchmark, a library or a machine.

Everything stays in this repository. Nothing here opens merge requests or pushes to
eclipse-score or eclipse-iceoryx.

**Checking a change before it is merged:** [PIPELINES.md](PIPELINES.md) describes the LoLa pipeline, the iceoryx2 pipeline and
the separate comparison, and has one command to try them.

## The gate: is a new release slower?

```
config.toml          versions, core, rounds, accepted slowdowns
full_run.sh          build, load scenario, profile, gate, dashboard
board_run.sh         the same on a board over ssh: build here, copy, measure there
  ab_run.sh          reference, control (the reference again) and candidate in turn, several rounds
  gate.py            pass / fail / too noisy to decide     -> results/<target>/<run_id>/gate.{json,md}
  profile.sh         perf and flamegraphs                   -> results/<target>/<run_id>/profile/
  store.py           all results in SQLite, CSV export      -> results.db
  dashboard.py       one HTML file that works offline       -> report/dashboard.html
```

`.github/workflows/benchmark-regression.yml` does the same on GitHub's x86-64 and Arm64 runners when
`config.toml` changes, and every night for the newest upstream commits (`upstream.py`). A benchmark fails the gate only if it is outside its noise band in every round
while the control was quiet.

## Flow of a single run

```
run_benchmarks.sh ──> results/<target>/<run_id>/       raw: lola_*.json (+ .log), iox2_api_p<P>_r<n>.log, meta.json
        │                (local, TARGET=user@board, TARGET=adb:<serial>, TARGET=qemu-aarch64)
normalize.py ───────> results/<target>/<run_id>/normalized.json   one schema for all libraries
        │       └───> history/runs.jsonl                           one line per run (append only)
        │
detect_regression.py  vs baseline/<target>/baseline.json  -> regression_report.{json,md}, exit 1 on regression
        │
compare_libraries.py ─> results/<target>/<run_id>/comparison.md   LoLa vs iceoryx2 for comparable APIs

make_baseline.py: several runs of one target -> baseline/<target>/baseline.json (values pooled)
```

`pipeline.sh` runs run → normalize → history → comparison → regression check.

## Versions: S-CORE 1.0

Since 22 Dec 2026 the baselines use the S-CORE 1.0 versions:

| Repository | Version | Worktree | Benchmark patches |
|---|---|---|---|
| eclipse-score/communication | `v0.7.0` (`e4fba937`) | `~/score/communication-1.0` | [`../lola-iceoryx2/patches/communication`](../lola-iceoryx2/patches/communication) (apply cleanly) |
| eclipse-iceoryx/iceoryx2 | `v0.5.0` (`dfb22a39f`) | `~/score/iceoryx2-1.0` | [`../lola-iceoryx2/patches/iceoryx2-v0.5.0`](../lola-iceoryx2/patches/iceoryx2-v0.5.0) (port of the main patch: no `[lints]`/features in the v0.5.0 workspace, `iceoryx2-bb-log`, `ThreadBuilder::affinity(cpu)`) |

The older worktrees `~/score/communication-pr` and `~/score/iceoryx2-pr` (upstream `main` of
18 Dec 2026) are still the script defaults; set `COMM_WT`/`IOX_WT`/`LOLA_BIN_DIR`/`IOX_BIN` to use
the 1.0 ones (see the commands below). iceoryx2 v0.5.0 needs libclang for bindgen at build time.

## Commands (WSL / Linux)

```bash
cd benchmarks/pipeline

# S-CORE 1.0 binaries on this laptop
export COMM_WT=~/score/communication-1.0 IOX_WT=~/score/iceoryx2-1.0 \
       LOLA_BIN_DIR=~/score/bench-bin/x86_64-linux-score1.0 \
       IOX_BIN=~/score/iceoryx2-1.0/target/release/benchmark-publish-subscribe-api
bash pipeline.sh                         # run + normalize + history + comparison + regression check

# a Linux board over ssh (aarch64 binaries; the LoLa config folder is copied along)
TARGET=root@my-board TARGET_NAME=jetson-orin-nano \
  LOLA_BIN_DIR=~/score/bench-bin/aarch64-linux-score1.0 \
  IOX_BIN=~/score/iceoryx2-1.0/target/aarch64-unknown-linux-gnu/release/benchmark-publish-subscribe-api \
  bash pipeline.sh
# QNX board: add PIN_CMD="on -C {core}"; adb: TARGET=adb:<serial>

SKIP_RUN=1 OUT=results/<target>/<run_id> bash pipeline.sh    # reprocess an existing results folder
python3 make_baseline.py results/<target>/<id1>/normalized.json ... --out baseline/<target>/baseline.json
python3 detect_regression.py baseline/<target>/baseline.json results/<target>/<run_id>/normalized.json \
        --thresholds baseline/thresholds.json --md-out report.md --json-out report.json
python3 compare_libraries.py results/<target>/<run_id>/normalized.json --out comparison.md
python3 history.py list
python3 history.py trend AllocateOnly

make test                                # self-tests (python3 -m unittest discover -s tests -v)
```

Defaults: core 2, iceoryx2 at 64 B / 4 KiB / 5 MiB with 5 repeats of 1 000 000 iterations each,
warning when the target's load average is above `MAX_LOAD` (2). All variables are listed at the
top of [`run_benchmarks.sh`](run_benchmarks.sh).

## Targets and board mode

`TARGET` selects where the binaries run; `TARGET_NAME` (derived from `TARGET` when not set) names
the folders `results/<target>/` and `baseline/<target>/` and is written to `meta.json`.

| TARGET | How |
|---|---|
| unset | this machine (`wsl2-x86_64` on this laptop) |
| `user@host` | `scp` binaries and the LoLa config to `$REMOTE_DIR` (default `/tmp/sdv-bench`), run with `ssh` pinned by `$PIN_CMD` (default `taskset -c {core}`, QNX `on -C {core}`), `scp` the JSON back |
| `adb` / `adb:<serial>` | the same with `adb push/shell/pull` |
| `qemu-aarch64` | aarch64 binaries on this machine under `qemu-aarch64-static` (`QEMU_SYSROOT`, `QEMU_LIB_PATH`); smoke test only, timings are emulated |

The LoLa benchmarks read `score/mw/com/performance_benchmarks/api_microbenchmarks/config/*.json`
relative to their working folder, so locally they start in the communication worktree and on a
board in `$REMOTE_DIR`, where that folder is copied first.

On a board, `meta.json` records the board's `uname`, CPU and core count (collected there), and
`normalize.py` uses that as the run's host. `detect_regression.py` refuses (exit 2) to compare a
run with a baseline of another target unless `--allow-cross-target` is given, and
`make_baseline.py` refuses to merge runs of different targets.

### Qualcomm Device Cloud session

[`qdc_session.sh`](qdc_session.sh) runs one session on a QDC Linux board (RB3 Gen 2, IQ-9075, RB5):
a check that the binaries start, one full pass, an optional A/B check of two LoLa builds, then more
full passes. Results are copied back after every benchmark, because QDC cleans the board afterwards.
It opens the [SSH tunnel](https://qdc.qualcomm.com/support/user-guide/interactive-sessions/interact-with-devices/iot-session)
itself and picks the fastest core, since these chips mix fast and slow cores.

```bash
bash qdc_session.sh prep      # before the session: checks the local files, uses no minutes
KEY=/path/to/qdc.pem SESSION=<number after "sa" in the Connect dialog> BOARD=rb3gen2 bash qdc_session.sh run
```

If the board offers no ssh login, add `VIA=adb`. Qualcomm Device Cloud marks device information as
confidential under its access agreement, so `results/qdc-*/` and `baseline/qdc-*/` are git-ignored
and the runs are not added to `history/runs.jsonl`. Do not publish them without Qualcomm's approval.
The flow was tested against a local ssh server and a stand-in `adb`, with stub binaries, not yet on a QDC board.

### Cross-building for aarch64 Linux (no sudo needed)

```bash
# LoLa (Bazel downloads the S-CORE GCC 12.2 aarch64 toolchain)
cd ~/score/communication-1.0
bazel build --config=linux_arm64_gcc_12 -c opt //score/mw/com/performance_benchmarks/api_microbenchmarks:all
mkdir -p ~/score/bench-bin/aarch64-linux-score1.0
cp -L bazel-bin/score/mw/com/performance_benchmarks/api_microbenchmarks/lola_*_benchmark ~/score/bench-bin/aarch64-linux-score1.0/

# iceoryx2 v0.5.0, linked with the same toolchain; libclang from the Ubuntu package unpacked into ~/.local
TC=$(bazel info output_base)/external/score_bazel_cpp_toolchains++gcc+score_gcc_aarch64_toolchain_pkg
LLVM=~/.local/opt/sysroot-tools/usr/lib/llvm-18
rustup target add aarch64-unknown-linux-gnu
cd ~/score/iceoryx2-1.0
LIBCLANG_PATH=$LLVM/lib \
CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER=$TC/bin/aarch64-unknown-linux-gnu-gcc \
CC_aarch64_unknown_linux_gnu=$TC/bin/aarch64-unknown-linux-gnu-gcc \
BINDGEN_EXTRA_CLANG_ARGS_aarch64_unknown_linux_gnu="--sysroot=$TC/aarch64-unknown-linux-gnu/sysroot -I$LLVM/lib/clang/18/include" \
  cargo build --release --target aarch64-unknown-linux-gnu -p benchmark-publish-subscribe-api

# smoke test under qemu (qemu-user-static and libclang were fetched with `apt-get download` + `dpkg-deb -x`)
PATH=~/.local/opt/sysroot-tools/usr/bin:$PATH TARGET=qemu-aarch64 \
  QEMU_SYSROOT=$TC/aarch64-unknown-linux-gnu/sysroot QEMU_LIB_PATH=$TC/aarch64-unknown-linux-gnu/lib64 \
  LOLA_ARGS=--benchmark_min_time=0.01s IOX_ITERS=20000 IOX_REPEATS=1 NO_HISTORY=1 bash pipeline.sh
```

The aarch64 binaries are dynamically linked against glibc (`/lib/ld-linux-aarch64.so.1`) and the
toolchain's libstdc++; on a board without a matching libstdc++, copy
`$TC/aarch64-unknown-linux-gnu/lib64/libstdc++.so.6` along and set `LD_LIBRARY_PATH`.

### LoLa over several releases

`version_history.sh` builds the same benchmark source against older `communication` releases with one compiler
(GCC 12.2) and runs them interleaved, so only the library and its own dependencies change:

```bash
bash version_history.sh build            # x86_64; add "aarch64" for a board
CPU_CORE=2 bash version_history.sh run   # 3 rounds, writes results/<target>/versions-<time>/trend.md
```

| S-CORE release | communication |
|---|---|
| 0.6 (Feb 2026) | 0.1.3 |
| 0.7 (May 2026) | 0.2.1 |
| 0.8 (Jul 2026) | 0.3.0 |
| 0.9 (Sep 2026) | 0.4.0 |
| 0.10 (Nov 2026) | 0.6.0 |
| 1.0 (Dec 2026) | 0.7.0 |
| newest communication release | 0.8.0 |

All releases get `-O2 -DNDEBUG` from `-c opt`. Newer releases also compile with `-D_FORTIFY_SOURCE=2`, so the
script sets that for every release and records the flags in a `FLAGS` file next to the binaries. Without it the
medians differ by at most 5 %. 0.1.3 uses an older toolchain package without `-fstack-protector`,
`-fno-omit-frame-pointer` and `-ffunction-sections`; that difference remains.

#### 22 Dec 2026: seven releases on a laptop (WSL2, core 2, mains power, 3 interleaved rounds)

Median ns. A step is marked when every round was outside the noise band: **bold** = faster, *italic* = slower.

| communication (S-CORE) | Allocate + Send | Allocate | Send | GetNewSamples | GetNumNewSamplesAvailable |
|---|---:|---:|---:|---:|---:|
| 0.1.3 (0.6) | 7,280.8 | 278.7 | 114.9 | 638.9 | 837.7 |
| 0.2.1 (0.7) | **452.8** | **104.4** | **83.7** | **468.2** | **222.5** |
| 0.3.0 (0.8) | 469.2 | 106.9 | 85.6 | **371.7** | 222.2 |
| 0.4.0 (0.9) | 470.4 | *116.0* | 86.4 | 373.1 | 223.4 |
| 0.6.0 (0.10) | **288.3** | *132.0* | **75.4** | **145.3** | **126.8** |
| 0.7.0 (1.0) | **257.4** | **88.5** | **65.8** | 147.2 | 122.1 |
| 0.8.0 | 273.6 | *101.0* | 66.0 | 153.6 | 127.5 |
| 0.1.3 to 0.8.0 | -96.2 % | -63.8 % | -42.4 % | -75.8 % | -84.8 % |

The 0.8.0 Allocate step (+14.7 %) matches commit ece42e28, see the bisect above. Changing only the last line of
`SkeletonEvent::Allocate()` in 0.8.0 removes it (AllocateOnly, median ns, 3 interleaved rounds: 0.7.0 90.0,
0.8.0 101.2, with `return allocate_result;` 85.1, with an in-place `Result{std::in_place, ...}` 88.9). Which commits caused the other
steps was not traced. GetNewSamples receives up to 25 samples per call while a sender runs on the same core.

0.1.3 has no aarch64 toolchain, so a board run starts at 0.2.1. For a Qualcomm Device Cloud session, set
`VERSIONS_DIR` in `qdc_session.sh`.

## What is measured

| Library | Binary | Results |
|---|---|---|
| LoLa | `lola_set_receive_handler_benchmark` | SetReceiveHandler, SetAndUnsetReceiveHandler |
| LoLa | `lola_event_latency_benchmark` | EventDeliveryLatency (+ counter `one_way_delivery_ns`) |
| LoLa | `lola_method_call_benchmark` | MethodCallRoundTrip (in-process) |
| LoLa | `lola_allocate_send_benchmark` (upstream) | AllocateSend, AllocateOnly, SendOnly |
| LoLa | `lola_get_new_samples_benchmark` (upstream) | GetNewSamples |
| LoLa | `lola_get_num_new_samples_available_benchmark` (upstream) | GetNumNewSamplesAvailable |
| iceoryx2 | `benchmark-publish-subscribe-api` | `ipc`/`local` × composite L, LS, LSR, LSH and derived loan, send, receive, has_samples, per payload |

LoLa benchmarks run 10 repetitions each (Google Benchmark, real time). iceoryx2 prints one value
per metric and run, so its spread comes from `IOX_REPEATS` runs.

## Normalized schema

```json
{
  "schema_version": 1, "run_id": "20261222-094048", "timestamp": "2026-12-22T09:40:48+05:30",
  "host": {"os": "Linux", "kernel": "...-WSL2", "cpu_model": "...", "logical_cpus": 24, "wsl": true},
  "meta": {"target": {"name": "wsl2-x86_64", "kind": "local", "pin": "taskset -c 2", "emulated": false},
           "cpu_core": 2, "load_avg_before": [..], "communication_rev": "v0.7.0-3-g9d3bcfae",
           "iceoryx2_rev": "v0.5.0-1-gccb7eb97f", ...},
  "sources": ["lola_allocate_send_benchmark.json", "iox2_api_p64_r1.log", ...],
  "results": [
    {"id": "iceoryx2/ipc/api/send@payload_bytes=64", "library": "iceoryx2", "benchmark": "ipc/api/send",
     "params": {"payload_bytes": 64}, "unit": "ns",
     "mean": 33.4, "median": 33.2, "stddev": 1.2, "cv": 0.036, "min": 31.8, "max": 35.9,
     "samples": 5, "values": [..]}
  ]
}
```

`id` = `library/benchmark[@params]` is the key the regression check matches on. All times are
ns, `cv` is a fraction. Google Benchmark suffixes such as `repeats:10/process_time/real_time/threads:1`
are dropped from the name. `min`, `max` and `values` are missing when only aggregates were
available (console logs).

## Regression rule

For each baseline result, on the median (fallback mean):

- `change = (current - baseline) / baseline`
- `noise band = max(threshold, 2 × cv)`, with the baseline cv when the baseline has more than one
  sample, else the current run's cv
- **REGRESSION** if `change > +band`, **improved** if `change < -band`, else ok; differences below
  1 ns are always ok
- missing and new benchmarks are listed; `--fail-on-missing` makes missing ones fail too

Default threshold 5 %. [`baseline/thresholds.json`](baseline/thresholds.json) sets 20 % for the
iceoryx2 values derived by subtraction and 100 % for `has_samples` (close to the noise floor);
`baseline/<target>/thresholds.json` overrides it for one target. Rules match the result id with
`fnmatch` patterns; `"ignore": true` skips a benchmark.

## Baselines

| File | What |
|---|---|
| [`baseline/wsl2-x86_64/baseline.json`](baseline/wsl2-x86_64/baseline.json) | **active**: S-CORE 1.0 versions, 5 idle runs of 22 Dec 2026 merged (LoLa 50 samples, iceoryx2 25 samples per result) |
| [`baseline/wsl2-x86_64/comparison.md`](baseline/wsl2-x86_64/comparison.md) | LoLa vs iceoryx2 table of that baseline |
| [`baseline/wsl2-x86_64/baseline-20261218.json`](baseline/wsl2-x86_64/baseline-20261218.json) | first baseline: upstream `main` of 18 Dec, rebuilt from console logs (`make baseline`), loaded host, iceoryx2 single runs |

No board has a baseline yet; `pipeline.sh` prints the `make_baseline.py` command when it finds none.

## Results so far

### 30 Dec 2026: gate run on GitHub runners, LoLa v0.8.0 against v0.7.0 (S-CORE 1.0)

[`results/github-x86_64/52766294838`](results/github-x86_64/52766294838/gate.md) (Xeon 8573C) and
[`results/github-arm64/52766294838`](results/github-arm64/52766294838/gate.md) (Neoverse-N2), 3 rounds.
The control moved in 0 of 58 benchmarks on both machines. AllocateOnly is slower by 14.8 % (x86-64) and
12.1 % (Arm64) and AllocateSend by 5.8 % on Arm64; `config.toml` lists them as known (commit ece42e28), so
the gate passes. GetNewSamples on x86-64 is 7.0 % slower in the median, inside its wider noise band: worth watching.
No message was lost in the load scenario.

### 22 Dec 2026: S-CORE 1.0 baseline on this laptop (idle WSL2, core 2)

Five runs, [`results/wsl2-x86_64/20261222-0940..0952`](results/wsl2-x86_64). The first run started
right after the Bazel builds (load 6.6); the other four at load ≤ 1.3.

- **No false alarms:** each of the 5 runs against the merged baseline: 58 ok. Leave one out
  (run 5 against a baseline of runs 1–4): 58 ok.
- LoLa cv per result is 1–3 % over 50 samples, so the 5 % threshold is the effective band for LoLa.

LoLa vs iceoryx2 at S-CORE 1.0 (median ns, iceoryx2 `ipc` at 5 MiB):

| API | LoLa v0.7.0 | iceoryx2 v0.5.0 | LoLa / iceoryx2 |
|---|---:|---:|---:|
| Allocate / loan | 90.3 | 94.9 | 0.95x |
| Send | 71.3 | 33.9 | 2.10x |
| Allocate + Send | 260.1 | 128.2 | 2.03x |
| Receive (GetNewSamples) | 153.1 | 52.8 | 2.90x |
| Has samples | 119.0 | 1.9 | n/a (iceoryx2 value at noise floor) |

### 22 Dec 2026: single control run of the `main` binaries (same session)

[`results/wsl2-x86_64/20261222-095647`](results/wsl2-x86_64/20261222-095647) ran the 18 Dec
`main` worktrees right after the baseline runs and was checked against the 1.0 baseline
([report](results/wsl2-x86_64/20261222-095647/regression_report_vs_score1.0.md)): 32 regression,
1 improved, 25 ok. Differences between versions, one run only, to be confirmed:

- LoLa `main` vs v0.7.0: AllocateOnly +26.8 %, AllocateSend +12.5 %; GetNumNewSamplesAvailable
  −8.0 %; the other LoLa results within ±2 %.
- iceoryx2 `main` (Dec 2026) vs v0.5.0 (Dec 2024): LS composites +11–15 %, derived send +36–48 %;
  loan, receive and LSR within the bands.

### 22 Dec 2026: interleaved control, `main` vs S-CORE 1.0 (3 pairs)

[`results/wsl2-x86_64/control-20261222-1002/`](results/wsl2-x86_64/control-20261222-1002):
laptop on mains power (100 %, Windows "Balanced" plan), idle (load ≤ 1.1), core 2. The two
versions ran alternately (1.0, main, 1.0, main, 1.0, main) so that drift hits both alike;
iceoryx2 pairs at 10:02–10:21, LoLa pairs at 10:26–10:44 (a script bug skipped LoLa in the first
pass, see below). `compare_versions.py` checks main against 1.0 in each pair with the regression
rule and reports the median change and its range
([full report](results/wsl2-x86_64/control-20261222-1002/main_vs_score1.0.md)).

Differences that hold in all 3 pairs (main vs 1.0, median change, range):

| Benchmark | 1.0 ns | main ns | Change | Range |
|---|---:|---:|---:|---|
| LoLa AllocateOnly | 88.3 | 115.4 | **+30.4 %** | +29.8 .. +30.9 % |
| LoLa AllocateSend | 258.9 | 293.3 | **+13.8 %** | +13.0 .. +14.2 % |
| LoLa GetNumNewSamplesAvailable | 118.6 | 110.1 | **−6.3 %** | −7.7 .. −6.0 % |
| iceoryx2 LS (loan+send), 6 configs | 126–128 | 142–147 | +13 .. +16 % | +10 .. +16 % |
| iceoryx2 LSH (loan+send+has_samples), 6 configs | 127–131 | 146–152 | +13 .. +17 % | +12 .. +18 % |
| iceoryx2 LSR (loan+send+receive), 6 configs | 180–183 | 219–228 | +20 .. +27 % | +19 .. +27 % |
| iceoryx2 derived send, 6 configs | 31–34 | 43–48 | +38 .. +46 % | +28 .. +54 % |
| iceoryx2 derived receive, 6 configs | 53–56 | 77–81 | +38 .. +54 % | +33 .. +61 % |

Unchanged within the bands: the other LoLa results (SendOnly, GetNewSamples, EventDeliveryLatency,
MethodCallRoundTrip −4.7 %, SetReceiveHandler, SetAndUnsetReceiveHandler) and iceoryx2 loan
(+3–5 %). iceoryx2 has_samples stays at the noise floor (1–6 ns) and is not a finding.

So the single control run below was right about the direction and size. The cause of the LoLa
AllocateOnly step was then found by testing the two commits that touch the allocate path
([`allocate-bisect-20261222/REPORT.md`](results/wsl2-x86_64/allocate-bisect-20261222/REPORT.md)):
`ece42e28` "Make SamplePtr rebind constructors explicit" adds +26.9 % to AllocateOnly in all 3
interleaved pairs, and reverting only that commit on main takes AllocateOnly from 114.6 to 92.6 ns
(−19.3 %, all 3 pairs). `6884ab52` makes GetNumNewSamplesAvailable about 6 % faster. iceoryx2 `main` is two years after v0.5.0, so its numbers describe a different library
generation.

Script fix found by this run: `run_benchmarks.sh` now turns a relative `OUT` into an absolute
path. The LoLa binaries start in the communication worktree, so a relative `--benchmark_out`
pointed to a folder that does not exist there and Google Benchmark refused to run. A self-test
covers it.

### 21 Dec 2026: first run (`main`, before the 1.0 switch)

[`results/wsl2-x86_64/20261221-234154`](results/wsl2-x86_64/20261221-234154): 8 regressions
against the 18 Dec baseline. Every directly measured result of that run is 23–33 % slower
(median 27 %) than the same `main` binaries in the 22 Dec control run, for LoLa and iceoryx2
alike, so the 21 Dec numbers reflect the host state that evening
(power or frequency state), not code. Run on mains power with a fixed power plan, and compare
only runs taken under the same conditions.

### 22 Dec 2026: qemu-aarch64 smoke test

[`results/qemu-aarch64/20261222-093731`](results/qemu-aarch64/20261222-093731): all six aarch64
LoLa binaries and the aarch64 iceoryx2 benchmark (v0.5.0) ran under qemu user mode through the
board mode (`TARGET=qemu-aarch64`), 58 results normalized. Timings are emulated (3–15× slower)
and are not a baseline; the run proves the cross-build and the board-mode flow.

## Hackathon requirements covered

From the February 2026 S-CORE performance hackathon, Challenge 5 (Performance Regression Detection
Framework):

| Requirement | Status |
|---|---|
| 1. iceoryx2 micro-benchmarks | `../lola-iceoryx2/patches/iceoryx2-v0.5.0` |
| 2. LoLa micro-benchmarks | `../lola-iceoryx2/patches/communication` and three upstream benchmarks |
| 3. Load and macro benchmarks | [`../vehicle-scenario`](../vehicle-scenario), with P50, P95 and P99 of every message |
| 4. Data pipeline | `config.toml`, `run_benchmarks.sh`, `normalize.py`, `store.py` (SQLite, CSV), `history/runs.jsonl` |
| 5. Regression detection in CI | `ab_run.sh`, `gate.py`, `.github/workflows/benchmark-regression.yml` on x86-64 and Arm64; `detect_regression.py` against a stored baseline |
| 6. Profiling and flamegraphs | `profile.sh`, `flamegraph.py`, both libraries |
| 7. Documentation | `GETTING_STARTED.md`, `EXTENDING.md`, this file |
| 8. PCAPNG capture | left out on purpose: a debugging aid, it does not help to find a slowdown |

Not covered: QNX (its non-commercial licence does not allow publishing results) and a dedicated
machine for CI. The GitHub runners are shared virtual machines, which is why every run carries a control.

## Origin of the files

In December 2026 the laptop was searched (WSL `~`, `~/hackathon`, `~/Downloads`, `/tmp`;
Windows Downloads, Documents, Desktop and the SDV folder) for the February scripts
`parse_criterion_results.py`, `detect_regression.py`, `parse_gbench_results.py`,
`compare_libraries.py`, `example_baseline.json`, `example_current_with_regression.json`,
`REGRESSION_DETECTION_GUIDE.md` and the criterion crate `~/hackathon/iceoryx2_benchmarks`.
None of them was found; `~/hackathon` no longer exists. The only February file found is the
notebook `~/regression_dashboard.ipynb` (7 Feb 2026), copied unchanged to
[`hackathon-feb2026/regression_dashboard.ipynb`](hackathon-feb2026/regression_dashboard.ipynb).
Its numbers are hard-coded (section 1 from an earlier run, sections 2–4 mock data); the
5 % threshold rule is kept here.

All Python files in this folder were written new in December 2026 and reuse the February file
names. `parse_criterion_results.py` reads criterion's `estimates.json`/`sample.json` for any
criterion benchmark; the iceoryx2 API benchmark prints text and is parsed by
`parse_iceoryx2_results.py`.

## Files

| File | Purpose |
|---|---|
| `config.toml`, `config.py` | the settings of all scripts |
| `full_run.sh`, `build_lola.sh`, `build_iceoryx2.sh` | everything in one command, and the builds |
| `board_run.sh`, `zig_tools.py` | cross-build for Arm64 and run on a board |
| `upstream.py` | which versions a run compares |
| `library_gate.sh`, `checkout.sh`, `callers/` | the pipeline for a change in one library, see [PIPELINES.md](PIPELINES.md) |
| `demo.sh`, `demo/` | try that pipeline with a harmless and a slow change |
| `compare_run.sh`, `report_run.py` | LoLa and iceoryx2 side by side; the dashboard of one run |
| `ab_run.sh`, `gate.py` | reference, control and candidate in turn, and the decision |
| `profile.sh`, `flamegraph.py` | perf recording, folded stacks, flamegraph SVG |
| `store.py` | SQLite database and CSV export |
| `dashboard.py`, `dashboard/` | HTML dashboard and Markdown report |
| `run_benchmarks.sh` | runs the benchmarks locally, on a board (ssh/adb) or under qemu; writes raw results and `meta.json` |
| `pipeline.sh` | run → normalize → history → comparison → regression check against `baseline/<target>/` |
| `benchlib.py` | schema, statistics, host info, history helpers |
| `parse_gbench_results.py` | Google Benchmark JSON and console table → normalized |
| `parse_iceoryx2_results.py` | iceoryx2 `benchmark-publish-subscribe-api` text → normalized |
| `parse_criterion_results.py` | criterion `estimates.json` → normalized |
| `normalize.py` | one results folder → `normalized.json` (+ history) |
| `make_baseline.py` | merges runs of one target into a baseline |
| `compare_versions.py` | two versions from interleaved run pairs: median change, range, which differences hold in every pair |
| `version_history.sh`, `version_trend.py` | the same LoLa benchmarks on several releases, and the trend report |
| `detect_regression.py` | baseline vs current, report, exit code, cross-target guard |
| `compare_libraries.py` | LoLa vs iceoryx2 markdown table with caveats |
| `history.py` | list runs, trend of one benchmark |
| `baseline/` | baselines per target and thresholds |
| `history/runs.jsonl` | run history |
| `results/<target>/<run_id>/` | committed runs (raw + normalized + reports) |
| `tests/` | self-tests: parsers, regression rule, board-mode commands (dry run), baselines |
