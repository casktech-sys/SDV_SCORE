# LoLa vs iceoryx2 (baseline-score1.0-20261222, 2026-12-22T09:56:33+05:30)

Median ns per call. LoLa: 5 MiB sample type. iceoryx2: `ipc` service, payload 5,242,880 B, copy=false.

| API | LoLa ns | iceoryx2 ns | LoLa / iceoryx2 | Note |
|---|---:|---:|---:|---|
| Allocate / loan | 90.3 (cv 1.3 %) | 94.9 (cv 2.2 %) | 0.95x | iceoryx2 loan includes releasing the sample; LoLa AllocateOnly times only Allocate() (release is untimed) |
| Send | 71.3 (cv 2.3 %) | 33.9 (cv 8.2 %) | 2.10x | iceoryx2 value derived: LS - L |
| Allocate + Send | 260.1 (cv 1.6 %) | 128.2 (cv 1.8 %) | 2.03x | both measured directly |
| Receive (GetNewSamples) | 153.1 (cv 1.2 %) | 52.8 (cv 4.8 %) | 2.90x | LoLa: one GetNewSamples call, up to 25 samples, sender thread running; iceoryx2: one receive, derived LSR - LS |
| Has samples (GetNumNewSamplesAvailable) | 119.0 (cv 1.0 %) | 1.9 (cv 107.0 %) | 62.65x | iceoryx2 value derived: LSH - LS; small, noisy, can reach 0 |

## iceoryx2 by payload (median ns, `ipc`)

| API | 64 B | 4,096 B | 5,242,880 B |
|---|---:|---:|---:|
| api/loan | 95.2 | 95.3 | 94.9 |
| api/send | 33.2 | 31.5 | 33.9 |
| api/receive | 53.8 | 52.3 | 52.8 |
| api/has_samples | 1.1 | 1.4 | 1.9 |
| composite/L | 95.2 | 95.3 | 94.9 |
| composite/LS | 128.4 | 127.3 | 128.2 |
| composite/LSR | 181.8 | 180.2 | 181.7 |
| composite/LSH | 129.4 | 129.0 | 130.0 |

## LoLa benchmarks without a counterpart (median ns)

| Benchmark | ns | cv |
|---|---:|---:|
| LolaEventLatencyBenchmarkFixture/EventDeliveryLatency | 13,734.0 | 1.6 % |
| LolaEventLatencyBenchmarkFixture/EventDeliveryLatency/one_way_delivery_ns | 11,511.0 | 1.6 % |
| LolaMethodCallBenchmarkFixture/MethodCallRoundTrip | 142.7 | 2.9 % |
| LolaSetReceiveHandlerBenchmarkFixture/SetAndUnsetReceiveHandler | 465.7 | 1.3 % |
| LolaSetReceiveHandlerBenchmarkFixture/SetReceiveHandler | 421.8 | 1.2 % |

## Caveats

- Benchmarks are pinned to one CPU core on WSL2; absolute numbers are host specific. Compare runs from the same host only.
- iceoryx2 send, receive and has_samples are not measured alone: they are differences of composite loops (L, LS, LSR, LSH), so their noise is the sum of two measurements. has_samples is close to the noise floor.
- LoLa AllocateOnly/SendOnly use manual timing around a single call; iceoryx2 times a loop of 1 000 000 iterations and divides. Timer overhead (about 20-30 ns for two steady_clock reads) is included in the LoLa numbers.
- LoLa GetNewSamples receives up to 25 samples per call while a sender thread publishes on the same pinned core; it is not a per-sample cost.
- LoLa SetReceiveHandler, EventDeliveryLatency and MethodCallRoundTrip have no iceoryx2 counterpart in this set. MethodCallRoundTrip runs provider and consumer in one process, so it is not an inter-process round trip.
- The 18 Dec 2026 LoLa runs were taken while Bazel builds loaded the host (load average 7-19); compare against runs on an idle host before drawing conclusions.
