# Regression report: 20261221-234154 vs baseline baseline-20261218

Metric: median (ns). Default threshold 5 %, noise band = max(threshold, 2 x cv), changes under 1 ns are ignored.

**8 regression, 44 ok, 5 new, 1 not_comparable**

| Status | Benchmark | Baseline ns | Current ns | Change | Band | Note |
|---|---|---:|---:|---:|---:|---|
| REGRESSION | `iceoryx2/ipc/composite/LS@payload_bytes=64` | 169.6 | 178.9 | +5.5 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/local/api/send@payload_bytes=4096` | 42.4 | 56.9 | +34.2 % | ±22.8 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/local/composite/LS@payload_bytes=4096` | 161.8 | 181.3 | +12.1 % | ±6.8 % |  |
| REGRESSION | `iceoryx2/local/composite/LS@payload_bytes=5242880` | 163.8 | 177.0 | +8.1 % | ±5.5 % |  |
| REGRESSION | `iceoryx2/local/composite/LSH@payload_bytes=64` | 172.9 | 183.1 | +5.9 % | ±5.3 % |  |
| REGRESSION | `iceoryx2/local/composite/LSR@payload_bytes=4096` | 251.8 | 274.2 | +8.9 % | ±5.0 % |  |
| REGRESSION | `lola/LolaMethodCallBenchmarkFixture/MethodCallRoundTrip` | 161.0 | 178.4 | +10.8 % | ±5.0 % |  |
| REGRESSION | `lola/LolaSetReceiveHandlerBenchmarkFixture/SetReceiveHandler` | 496.0 | 538.3 | +8.5 % | ±7.7 % |  |
| ok | `iceoryx2/ipc/api/has_samples@payload_bytes=5242880` | 14.2 | 5.8 | -59.2 % | ±104.4 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| ok | `iceoryx2/ipc/api/has_samples@payload_bytes=64` | 8.8 | 3.4 | -61.4 % | ±280.2 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| ok | `iceoryx2/ipc/api/loan@payload_bytes=4096` | 123.8 | 121.1 | -2.2 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/api/loan@payload_bytes=5242880` | 116.9 | 124.1 | +6.2 % | ±22.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/api/loan@payload_bytes=64` | 115.4 | 130.6 | +13.2 % | ±35.1 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/api/receive@payload_bytes=4096` | 97.3 | 106.8 | +9.8 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/api/receive@payload_bytes=5242880` | 100.3 | 104.1 | +3.8 % | ±22.7 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/api/receive@payload_bytes=64` | 101.3 | 99.0 | -2.3 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/api/send@payload_bytes=4096` | 47.9 | 63.9 | +33.4 % | ±67.7 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/api/send@payload_bytes=5242880` | 53.4 | 62.0 | +16.1 % | ±28.2 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/api/send@payload_bytes=64` | 54.2 | 47.5 | -12.4 % | ±88.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/composite/L@payload_bytes=4096` | 123.8 | 121.1 | -2.2 % | ±11.4 % |  |
| ok | `iceoryx2/ipc/composite/L@payload_bytes=5242880` | 116.9 | 124.1 | +6.2 % | ±22.0 % |  |
| ok | `iceoryx2/ipc/composite/L@payload_bytes=64` | 115.4 | 130.6 | +13.2 % | ±35.1 % |  |
| ok | `iceoryx2/ipc/composite/LS@payload_bytes=4096` | 171.7 | 182.5 | +6.3 % | ±19.4 % |  |
| ok | `iceoryx2/ipc/composite/LS@payload_bytes=5242880` | 170.3 | 181.7 | +6.7 % | ±12.3 % |  |
| ok | `iceoryx2/ipc/composite/LSH@payload_bytes=4096` | 171.0 | 187.2 | +9.5 % | ±16.0 % |  |
| ok | `iceoryx2/ipc/composite/LSH@payload_bytes=5242880` | 184.5 | 188.1 | +2.0 % | ±13.8 % |  |
| ok | `iceoryx2/ipc/composite/LSH@payload_bytes=64` | 178.5 | 187.7 | +5.2 % | ±13.2 % |  |
| ok | `iceoryx2/ipc/composite/LSR@payload_bytes=4096` | 269.0 | 290.3 | +7.9 % | ±12.7 % |  |
| ok | `iceoryx2/ipc/composite/LSR@payload_bytes=5242880` | 270.6 | 291.3 | +7.6 % | ±12.5 % |  |
| ok | `iceoryx2/ipc/composite/LSR@payload_bytes=64` | 270.9 | 279.5 | +3.2 % | ±8.0 % |  |
| ok | `iceoryx2/local/api/has_samples@payload_bytes=4096` | 13.5 | 1.0 | -92.6 % | ±304.1 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| ok | `iceoryx2/local/api/has_samples@payload_bytes=5242880` | 26.5 | 4.1 | -84.5 % | ±156.0 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| ok | `iceoryx2/local/api/has_samples@payload_bytes=64` | 4.9 | 6.5 | +32.7 % | ±149.9 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| ok | `iceoryx2/local/api/loan@payload_bytes=4096` | 119.4 | 122.6 | +2.7 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/loan@payload_bytes=5242880` | 119.0 | 124.1 | +4.3 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/loan@payload_bytes=64` | 118.3 | 122.8 | +3.8 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/receive@payload_bytes=4096` | 90.1 | 92.5 | +2.7 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/receive@payload_bytes=5242880` | 106.0 | 91.8 | -13.4 % | ±31.4 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/receive@payload_bytes=64` | 91.5 | 97.3 | +6.3 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/send@payload_bytes=5242880` | 44.8 | 54.3 | +21.2 % | ±33.8 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/send@payload_bytes=64` | 49.8 | 54.0 | +8.4 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/composite/L@payload_bytes=4096` | 119.4 | 122.6 | +2.7 % | ±5.0 % |  |
| ok | `iceoryx2/local/composite/L@payload_bytes=5242880` | 119.0 | 124.1 | +4.3 % | ±9.4 % |  |
| ok | `iceoryx2/local/composite/L@payload_bytes=64` | 118.3 | 122.8 | +3.8 % | ±5.0 % |  |
| ok | `iceoryx2/local/composite/LS@payload_bytes=64` | 168.1 | 175.0 | +4.1 % | ±5.0 % |  |
| ok | `iceoryx2/local/composite/LSH@payload_bytes=4096` | 175.3 | 182.3 | +4.0 % | ±5.0 % |  |
| ok | `iceoryx2/local/composite/LSH@payload_bytes=5242880` | 190.3 | 183.4 | -3.6 % | ±5.0 % |  |
| ok | `iceoryx2/local/composite/LSR@payload_bytes=5242880` | 269.8 | 269.1 | -0.3 % | ±10.3 % | below 1.0 ns absolute |
| ok | `iceoryx2/local/composite/LSR@payload_bytes=64` | 259.6 | 272.3 | +4.9 % | ±5.0 % |  |
| ok | `lola/LolaEventLatencyBenchmarkFixture/EventDeliveryLatency` | 17,195.0 | 18,137.6 | +5.5 % | ±6.1 % |  |
| ok | `lola/LolaEventLatencyBenchmarkFixture/EventDeliveryLatency/one_way_delivery_ns` | 14,384.6 | 15,169.7 | +5.5 % | ±6.2 % |  |
| ok | `lola/LolaSetReceiveHandlerBenchmarkFixture/SetAndUnsetReceiveHandler` | 595.0 | 608.6 | +2.3 % | ±108.0 % |  |
| new | `lola/LolaAllocateSendBenchmarkFixture/AllocateSend` | - | 375.5 | - | - |  |
| new | `lola/LolaAllocateSendManualTimeBenchmarkFixture/AllocateOnly` | - | 141.6 | - | - |  |
| new | `lola/LolaAllocateSendManualTimeBenchmarkFixture/SendOnly` | - | 91.2 | - | - |  |
| new | `lola/LolaGetNewSamplesBenchmarkFixture/GetNewSamples` | - | 193.0 | - | - |  |
| new | `lola/LolaGetNumNewSamplesAvailableBenchmarkFixture/GetNumNewSamplesAvailable` | - | 140.0 | - | - |  |
| n/a | `iceoryx2/ipc/api/has_samples@payload_bytes=4096` | 0.0 | 4.5 | - | - | derived LSH - LS, close to the noise floor; only a doubling is flagged |
