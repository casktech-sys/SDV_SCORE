# LoLa vs iceoryx2 (20261221-234154, 2026-12-21T23:41:54+05:30)

Median ns per call. LoLa: 5 MiB sample type. iceoryx2: `ipc` service, payload 5,242,880 B, copy=false.

| API | LoLa ns | iceoryx2 ns | LoLa / iceoryx2 | Note |
|---|---:|---:|---:|---|
| Allocate / loan | 141.6 (cv 3.0 %) | 124.1 (cv 11.0 %) | 1.14x | iceoryx2 loan includes releasing the sample; LoLa AllocateOnly times only Allocate() (release is untimed) |
| Send | 91.2 (cv 1.7 %) | 62.0 (cv 14.1 %) | 1.47x | iceoryx2 value derived: LS - L |
| Allocate + Send | 375.5 (cv 3.3 %) | 181.7 (cv 6.1 %) | 2.07x | both measured directly |
| Receive (GetNewSamples) | 193.0 (cv 1.4 %) | 104.1 (cv 11.3 %) | 1.85x | LoLa: one GetNewSamples call, up to 25 samples, sender thread running; iceoryx2: one receive, derived LSR - LS |
| Has samples (GetNumNewSamplesAvailable) | 140.0 (cv 1.9 %) | 5.8 (cv 52.2 %) | 24.13x | iceoryx2 value derived: LSH - LS; small, noisy, can reach 0 |

## iceoryx2 by payload (median ns, `ipc`)

| API | 64 B | 4,096 B | 5,242,880 B |
|---|---:|---:|---:|
| api/loan | 130.6 | 121.1 | 124.1 |
| api/send | 47.5 | 63.9 | 62.0 |
| api/receive | 99.0 | 106.8 | 104.1 |
| api/has_samples | 3.4 | 4.5 | 5.8 |
| composite/L | 130.6 | 121.1 | 124.1 |
| composite/LS | 178.9 | 182.5 | 181.7 |
| composite/LSR | 279.5 | 290.3 | 291.3 |
| composite/LSH | 187.7 | 187.2 | 188.1 |

## LoLa benchmarks without a counterpart (median ns)

| Benchmark | ns | cv |
|---|---:|---:|
| LolaEventLatencyBenchmarkFixture/EventDeliveryLatency | 18,137.6 | 4.6 % |
| LolaEventLatencyBenchmarkFixture/EventDeliveryLatency/one_way_delivery_ns | 15,169.7 | 4.7 % |
| LolaMethodCallBenchmarkFixture/MethodCallRoundTrip | 178.4 | 3.2 % |
| LolaSetReceiveHandlerBenchmarkFixture/SetAndUnsetReceiveHandler | 608.6 | 5.0 % |
| LolaSetReceiveHandlerBenchmarkFixture/SetReceiveHandler | 538.3 | 6.0 % |

## Caveats

- Benchmarks are pinned to one CPU core on WSL2; absolute numbers are host specific. Compare runs from the same host only.
- iceoryx2 send, receive and has_samples are not measured alone: they are differences of composite loops (L, LS, LSR, LSH), so their noise is the sum of two measurements. has_samples is close to the noise floor.
- LoLa AllocateOnly/SendOnly use manual timing around a single call; iceoryx2 times a loop of 1 000 000 iterations and divides. Timer overhead (about 20-30 ns for two steady_clock reads) is included in the LoLa numbers.
- LoLa GetNewSamples receives up to 25 samples per call while a sender thread publishes on the same pinned core; it is not a per-sample cost.
- LoLa SetReceiveHandler, EventDeliveryLatency and MethodCallRoundTrip have no iceoryx2 counterpart in this set. MethodCallRoundTrip runs provider and consumer in one process, so it is not an inter-process round trip.
- The 18 Dec 2026 LoLa runs were taken while Bazel builds loaded the host (load average 7-19); compare against runs on an idle host before drawing conclusions.
