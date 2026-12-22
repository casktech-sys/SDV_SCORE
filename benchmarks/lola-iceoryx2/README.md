# LoLa (S-CORE mw::com) and iceoryx2 API benchmarks

These patches add benchmarks that measure the cost of individual communication APIs in
Eclipse S-CORE `communication` (LoLa / mw::com) and Eclipse iceoryx2. They are kept here
as patches and are not submitted upstream.

## Contents

| Path | What it is |
|---|---|
| `patches/communication/0001..0003` | 3 commits for eclipse-score/communication: `lola_set_receive_handler_benchmark`, `lola_event_latency_benchmark`, `lola_method_call_benchmark` (in `score/mw/com/performance_benchmarks/api_microbenchmarks`) |
| `patches/iceoryx2/0001` | 1 commit for eclipse-iceoryx/iceoryx2: new crate `benchmarks/publish-subscribe-api` (`benchmark-publish-subscribe-api`) |
| `patches/iceoryx2-v0.5.0/0001` | the same crate ported to iceoryx2 `v0.5.0` (S-CORE 1.0): no `[lints]`/features in the workspace, `iceoryx2-bb-log`, `ThreadBuilder::affinity(cpu)`. Used by [`../pipeline`](../pipeline) since 22 Dec 2026 |
| `apply_and_run.sh` | Creates worktrees `<repo>-pr` from the latest upstream `main`, applies the patches, runs format/copyright checks, builds and runs all benchmarks, and writes logs to `results-<date>/` |
| `results-20261218/` | Logs of the run on 18 Dec 2026 |

The patches are based on communication `77548b43` and iceoryx2 `320998e3a` (upstream `main` on 18 Dec 2026).

## How to run (Linux / WSL)

```bash
# needs local clones of both upstream repos, bazel (bazelisk) and cargo
COMM_REPO=~/score/communication ICEORYX_REPO=~/score/iceoryx2 \
  bash apply_and_run.sh .
```

Optional: `CPU_CORE=<n>` (default 2), `SKIP_LOLA=1`, `SKIP_ICEORYX=1`.

## Results, 18 Dec 2026

Host: WSL2, 24-thread x86-64 at 2.4 GHz, benchmarks pinned to core 2.

Checks: `bazel run //:format.check` passes. `//:copyright.check` exits with errors, but
they are all in upstream files; none of the files the patches add or change is flagged.
iceoryx2: `cargo fmt --check` and `cargo clippy` show no warnings, and both the cargo
release build and the Bazel build succeed.

### LoLa (`-c opt`, 10 repetitions, real time)

| Benchmark | mean | median | cv |
|---|---|---|---|
| SetReceiveHandler | 502 ns | 496 ns | 3.9 % |
| SetAndUnsetReceiveHandler | 713 ns | 595 ns | 54 % (CPU time 617 ns, cv 2.9 %) |
| EventDeliveryLatency (iteration) | 17 148 ns | 17 195 ns | 3.1 % |
| EventDeliveryLatency `one_way_delivery_ns` | 14 333 ns | 14 385 ns | 3.1 % |
| MethodCallRoundTrip (provider and consumer in one process) | 160 ns | 161 ns | 2.2 % |

### iceoryx2: per-API cost in ns/op (1 000 000 iterations, `copy=false`)

`send`, `receive` and `has_samples` are marginal costs derived by subtracting the composite loops.

| Service / API | 64 B | 4 KiB | 5 MiB |
|---|---|---|---|
| ipc loan (incl. release) | 115.4 | 123.8 | 116.9 |
| ipc send | 54.2 | 47.9 | 53.4 |
| ipc receive | 101.3 | 97.3 | 100.3 |
| ipc has_samples | 8.8 | 0.0 | 14.2 |
| local loan (incl. release) | 118.3 | 119.4 | 119.0 |
| local send | 49.8 | 42.4 | 44.8 |
| local receive | 91.5 | 90.1 | 106.0 |
| local has_samples | 4.9 | 13.5 | 26.5 |

The cost does not depend on payload size, as expected for zero-copy transfer.

### Caveats

- The LoLa benchmarks ran while Bazel builds were still loading the host (load average
  10–19). This is why SetAndUnsetReceiveHandler varies so much. Rerun on an idle machine
  before comparing numbers.
- The method call benchmark runs the provider and consumer in one process, so it is not an
  inter-process round trip.
- `ipc has_samples = 0.0` at 4 KiB is measurement noise: the derived value hit the floor
  (LSH 171.0 < LS 171.7 ns).
