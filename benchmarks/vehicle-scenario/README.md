# Vehicle scenario: LoLa and iceoryx2 under a realistic load

The per-call benchmarks in `../pipeline` time one API call in one process. This scenario measures what an
application sees: several processes, mixed sizes and rates, a busy CPU, and faults.

| Topic | Size | Rate | Received by |
|---|---|---|---|
| camera | 4 MiB | 30 per second | perception, display, recorder |
| radar | 64 KiB | 20 per second | perception, recorder |
| state | 256 B | 1,000 per second | perception, diagnostics, recorder |
| diag | 1 KiB | bursts of 16, 10 times per second | diagnostics, recorder |

Each topic has its own publisher process, so 8 processes run in total. Both libraries use the same roles,
payloads, record format and orchestration script.

| Case | What happens |
|---|---|
| `idle` | nothing else runs |
| `busy` | one busy loop per CPU core |
| `slow_sub` | the recorder holds each sample for 200 ms |
| `crash_sub` | the display is killed after a third of the run and restarted after two thirds |
| `crash_pub` | the radar publisher is killed and restarted the same way |

The report gives latency (P50, P95, P99, max), lost samples, samples that could not be sent, samples with wrong
content, and the time to the first sample after a restart.

## Build

iceoryx2 0.5.0 (the version in S-CORE 1.0):

    cd iceoryx2 && cargo build --release

LoLa (eclipse-score/communication v0.7.0), from a checkout of that repository:

    mkdir -p score/mw/com/performance_benchmarks/vehicle_scenario
    cp <this folder>/lola/{BUILD,scenario_lola.cpp} score/mw/com/performance_benchmarks/vehicle_scenario/
    bazel build -c opt //score/mw/com/performance_benchmarks/vehicle_scenario:scenario_lola

## Run

    IOX_BIN=iceoryx2/target/release/scenario-iceoryx2 LOLA_BIN=<path to scenario_lola> \
        ROUNDS=3 sh run_scenario.sh results/my-run
    python3 analyze.py results/my-run

One round of all cases takes about 2 minutes per library. `run_scenario.sh` needs only `sh`, so it also runs on a
board; copy `results/` back and run `analyze.py` on the host. More settings are listed at the top of the script.

## Reading the numbers

- Latency runs from just before `send()` to the moment the subscriber process holds the sample. Filling and checking
  the payload is not part of it.
- The library's wake-up is part of it: LoLa calls a receive handler on its own thread; with iceoryx2 the
  application waits on a listener, one thread per topic. Each library is used the way its own examples do.
- The faulty process is left out of the latency and loss figures.
- A lost sample was sent but never reached a subscriber. LoLa does not report a failed wake-up to the sender.
- Compare the libraries only within one run on one machine. Virtual machines (cloud, WSL2) add delays of
  milliseconds to the maximum. Real-time priorities are off by default; try `PREFIX="chrt -f 50"` (needs root).
- Do not commit results from hardware whose terms do not allow it; `results/` is ignored by git.

Results so far are in [RESULTS.md](RESULTS.md).

## Status

Both versions build and pass a short run of all five cases on Linux x86_64 (iceoryx2 0.5.0, LoLa v0.7.0).
When several LoLa subscribers start at the same moment, one may log "LockFile::Create failed ... File exists".
They race to create the same lock file; no effect on the received data was seen.
