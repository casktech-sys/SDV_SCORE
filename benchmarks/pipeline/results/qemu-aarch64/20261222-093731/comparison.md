# LoLa vs iceoryx2 (20261222-093731, 2026-12-22T09:37:31+05:30)

Median ns per call. LoLa: 5 MiB sample type. iceoryx2: `ipc` service, payload 5,242,880 B, copy=false.

| API | LoLa ns | iceoryx2 ns | LoLa / iceoryx2 | Note |
|---|---:|---:|---:|---|
| Allocate / loan | 2,428.3 (cv 10.5 %) | 1,051.2 (cv 0.0 %) | 2.31x | iceoryx2 loan includes releasing the sample; LoLa AllocateOnly times only Allocate() (release is untimed) |
| Send | 1,800.3 (cv 8.2 %) | 968.8 (cv 0.0 %) | 1.86x | iceoryx2 value derived: LS - L |
| Allocate + Send | 3,851.5 (cv 40.5 %) | 2,020.0 (cv 0.0 %) | 1.91x | both measured directly |
| Receive (GetNewSamples) | 2,866.0 (cv 14.5 %) | 350.4 (cv 0.0 %) | 8.18x | LoLa: one GetNewSamples call, up to 25 samples, sender thread running; iceoryx2: one receive, derived LSR - LS |
| Has samples (GetNumNewSamplesAvailable) | 1,623.5 (cv 13.2 %) | 0.0 (cv 0.0 %) | n/a | iceoryx2 value derived: LSH - LS; small, noisy, can reach 0 |

## iceoryx2 by payload (median ns, `ipc`)

| API | 64 B | 4,096 B | 5,242,880 B |
|---|---:|---:|---:|
| api/loan | 1,084.0 | 1,219.2 | 1,051.2 |
| api/send | 701.0 | 925.6 | 968.8 |
| api/receive | 743.8 | 591.9 | 350.4 |
| api/has_samples | 160.8 | 239.0 | 0.0 |
| composite/L | 1,084.0 | 1,219.2 | 1,051.2 |
| composite/LS | 1,785.0 | 2,144.8 | 2,020.0 |
| composite/LSR | 2,528.8 | 2,736.8 | 2,370.4 |
| composite/LSH | 1,945.9 | 2,383.8 | 1,998.9 |

## LoLa benchmarks without a counterpart (median ns)

| Benchmark | ns | cv |
|---|---:|---:|
| LolaEventLatencyBenchmarkFixture/EventDeliveryLatency | 44,234.5 | 25.2 % |
| LolaEventLatencyBenchmarkFixture/EventDeliveryLatency/one_way_delivery_ns | 30,350.3 | 34.6 % |
| LolaMethodCallBenchmarkFixture/MethodCallRoundTrip | 2,010.6 | 2.5 % |
| LolaSetReceiveHandlerBenchmarkFixture/SetAndUnsetReceiveHandler | 5,667.5 | 3.6 % |
| LolaSetReceiveHandlerBenchmarkFixture/SetReceiveHandler | 5,265.5 | 45.8 % |

## Caveats

- Benchmarks are pinned to one CPU core on WSL2; absolute numbers are host specific. Compare runs from the same host only.
- iceoryx2 send, receive and has_samples are not measured alone: they are differences of composite loops (L, LS, LSR, LSH), so their noise is the sum of two measurements. has_samples is close to the noise floor.
- LoLa AllocateOnly/SendOnly use manual timing around a single call; iceoryx2 times a loop of 1 000 000 iterations and divides. Timer overhead (about 20-30 ns for two steady_clock reads) is included in the LoLa numbers.
- LoLa GetNewSamples receives up to 25 samples per call while a sender thread publishes on the same pinned core; it is not a per-sample cost.
- LoLa SetReceiveHandler, EventDeliveryLatency and MethodCallRoundTrip have no iceoryx2 counterpart in this set. MethodCallRoundTrip runs provider and consumer in one process, so it is not an inter-process round trip.
- The 18 Dec 2026 LoLa runs were taken while Bazel builds loaded the host (load average 7-19); compare against runs on an idle host before drawing conclusions.
