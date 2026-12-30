# Regression report: 20261222-095647 vs baseline baseline-score1.0-20261222

Target: wsl2-x86_64 (baseline: wsl2-x86_64).

Metric: median (ns). Default threshold 5 %, noise band = max(threshold, 2 x cv), changes under 1 ns are ignored.

**32 regression, 1 improved, 25 ok**

| Status | Benchmark | Baseline ns | Current ns | Change | Band | Note |
|---|---|---:|---:|---:|---:|---|
| REGRESSION | `iceoryx2/ipc/api/has_samples@payload_bytes=4096` | 1.4 | 6.8 | +385.7 % | ±234.4 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| REGRESSION | `iceoryx2/ipc/api/has_samples@payload_bytes=64` | 1.1 | 8.3 | +654.5 % | ±265.0 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| REGRESSION | `iceoryx2/ipc/api/receive@payload_bytes=4096` | 52.3 | 76.2 | +45.7 % | ±20.0 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/ipc/api/receive@payload_bytes=5242880` | 52.8 | 80.3 | +52.1 % | ±20.0 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/ipc/api/receive@payload_bytes=64` | 53.8 | 83.7 | +55.6 % | ±30.0 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/ipc/api/send@payload_bytes=4096` | 31.5 | 46.7 | +48.3 % | ±33.5 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/ipc/api/send@payload_bytes=5242880` | 33.9 | 48.9 | +44.2 % | ±20.0 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/ipc/api/send@payload_bytes=64` | 33.2 | 46.5 | +40.1 % | ±30.7 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/ipc/composite/LS@payload_bytes=4096` | 127.3 | 143.3 | +12.6 % | ±5.7 % |  |
| REGRESSION | `iceoryx2/ipc/composite/LS@payload_bytes=5242880` | 128.2 | 146.9 | +14.6 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/ipc/composite/LS@payload_bytes=64` | 128.4 | 143.0 | +11.4 % | ±5.9 % |  |
| REGRESSION | `iceoryx2/ipc/composite/LSH@payload_bytes=4096` | 129.0 | 150.4 | +16.6 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/ipc/composite/LSH@payload_bytes=5242880` | 130.0 | 151.6 | +16.6 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/ipc/composite/LSH@payload_bytes=64` | 129.4 | 151.1 | +16.8 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/ipc/composite/LSR@payload_bytes=4096` | 180.2 | 222.5 | +23.5 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/ipc/composite/LSR@payload_bytes=5242880` | 181.7 | 228.0 | +25.5 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/ipc/composite/LSR@payload_bytes=64` | 181.8 | 225.3 | +23.9 % | ±7.8 % |  |
| REGRESSION | `iceoryx2/local/api/receive@payload_bytes=4096` | 54.4 | 73.5 | +35.1 % | ±20.0 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/local/api/receive@payload_bytes=5242880` | 54.5 | 77.1 | +41.5 % | ±20.0 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/local/api/send@payload_bytes=4096` | 32.2 | 43.8 | +36.0 % | ±20.0 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/local/api/send@payload_bytes=5242880` | 32.6 | 44.8 | +37.4 % | ±20.0 % | derived by subtracting two composite loops |
| REGRESSION | `iceoryx2/local/composite/LS@payload_bytes=4096` | 125.6 | 140.6 | +11.9 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/local/composite/LS@payload_bytes=5242880` | 126.2 | 141.9 | +12.4 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/local/composite/LS@payload_bytes=64` | 125.1 | 140.9 | +12.6 % | ±8.8 % |  |
| REGRESSION | `iceoryx2/local/composite/LSH@payload_bytes=4096` | 128.2 | 144.9 | +13.0 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/local/composite/LSH@payload_bytes=5242880` | 128.3 | 145.9 | +13.7 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/local/composite/LSH@payload_bytes=64` | 127.1 | 144.2 | +13.5 % | ±9.5 % |  |
| REGRESSION | `iceoryx2/local/composite/LSR@payload_bytes=4096` | 180.0 | 214.8 | +19.3 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/local/composite/LSR@payload_bytes=5242880` | 179.9 | 219.6 | +22.1 % | ±5.0 % |  |
| REGRESSION | `iceoryx2/local/composite/LSR@payload_bytes=64` | 180.2 | 217.2 | +20.5 % | ±12.9 % |  |
| REGRESSION | `lola/LolaAllocateSendBenchmarkFixture/AllocateSend` | 260.1 | 292.7 | +12.5 % | ±5.0 % |  |
| REGRESSION | `lola/LolaAllocateSendManualTimeBenchmarkFixture/AllocateOnly` | 90.3 | 114.4 | +26.8 % | ±5.0 % |  |
| improved | `lola/LolaGetNumNewSamplesAvailableBenchmarkFixture/GetNumNewSamplesAvailable` | 119.0 | 109.5 | -8.0 % | ±5.0 % |  |
| ok | `iceoryx2/ipc/api/has_samples@payload_bytes=5242880` | 1.9 | 4.9 | +157.9 % | ±214.1 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| ok | `iceoryx2/ipc/api/loan@payload_bytes=4096` | 95.3 | 96.6 | +1.4 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/api/loan@payload_bytes=5242880` | 94.9 | 98.5 | +3.8 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/api/loan@payload_bytes=64` | 95.2 | 98.0 | +2.9 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/ipc/composite/L@payload_bytes=4096` | 95.3 | 96.6 | +1.4 % | ±8.3 % |  |
| ok | `iceoryx2/ipc/composite/L@payload_bytes=5242880` | 94.9 | 98.5 | +3.8 % | ±5.0 % |  |
| ok | `iceoryx2/ipc/composite/L@payload_bytes=64` | 95.2 | 98.0 | +2.9 % | ±6.3 % |  |
| ok | `iceoryx2/local/api/has_samples@payload_bytes=4096` | 1.9 | 3.0 | +57.9 % | ±189.7 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| ok | `iceoryx2/local/api/has_samples@payload_bytes=5242880` | 2.4 | 2.6 | +8.3 % | ±154.4 % | derived LSH - LS, close to the noise floor; only a doubling is flagged; below 1.0 ns absolute |
| ok | `iceoryx2/local/api/has_samples@payload_bytes=64` | 1.4 | 4.3 | +207.1 % | ±380.8 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| ok | `iceoryx2/local/api/loan@payload_bytes=4096` | 93.3 | 96.6 | +3.5 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/loan@payload_bytes=5242880` | 93.6 | 97.4 | +4.1 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/loan@payload_bytes=64` | 93.8 | 96.6 | +3.0 % | ±20.0 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/receive@payload_bytes=64` | 54.2 | 76.5 | +41.1 % | ±48.4 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/api/send@payload_bytes=64` | 32.2 | 44.2 | +37.3 % | ±59.7 % | derived by subtracting two composite loops |
| ok | `iceoryx2/local/composite/L@payload_bytes=4096` | 93.3 | 96.6 | +3.5 % | ±5.0 % |  |
| ok | `iceoryx2/local/composite/L@payload_bytes=5242880` | 93.6 | 97.4 | +4.1 % | ±5.0 % |  |
| ok | `iceoryx2/local/composite/L@payload_bytes=64` | 93.8 | 96.6 | +3.0 % | ±15.1 % |  |
| ok | `lola/LolaAllocateSendManualTimeBenchmarkFixture/SendOnly` | 71.3 | 72.6 | +1.8 % | ±5.0 % |  |
| ok | `lola/LolaEventLatencyBenchmarkFixture/EventDeliveryLatency` | 13,734.0 | 13,717.5 | -0.1 % | ±5.0 % |  |
| ok | `lola/LolaEventLatencyBenchmarkFixture/EventDeliveryLatency/one_way_delivery_ns` | 11,511.0 | 11,474.3 | -0.3 % | ±5.0 % |  |
| ok | `lola/LolaGetNewSamplesBenchmarkFixture/GetNewSamples` | 153.1 | 152.2 | -0.6 % | ±5.0 % | below 1.0 ns absolute |
| ok | `lola/LolaMethodCallBenchmarkFixture/MethodCallRoundTrip` | 142.7 | 139.6 | -2.1 % | ±5.7 % |  |
| ok | `lola/LolaSetReceiveHandlerBenchmarkFixture/SetAndUnsetReceiveHandler` | 465.7 | 459.1 | -1.4 % | ±5.0 % |  |
| ok | `lola/LolaSetReceiveHandlerBenchmarkFixture/SetReceiveHandler` | 421.8 | 422.7 | +0.2 % | ±5.0 % | below 1.0 ns absolute |
