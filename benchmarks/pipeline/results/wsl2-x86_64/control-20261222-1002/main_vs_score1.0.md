# main vs S-CORE 1.0: 3 interleaved pairs

Pairs: `ctl-20261222-1002-p1-score1.0` / `ctl-20261222-1002-p1-main`; `ctl-20261222-1002-p2-score1.0` / `ctl-20261222-1002-p2-main`; `ctl-20261222-1002-p3-score1.0` / `ctl-20261222-1002-p3-main`

Metric: median ns. A difference counts in a pair when it is outside max(5 %, 2 x cv) or the per-benchmark rule in thresholds.json.

**33 slower in all pairs, 1 faster in all pairs, 7 mixed, 16 same, 1 incomplete**

| Verdict | Benchmark | S-CORE 1.0 ns | main ns | Change (median) | Range over pairs | Note |
|---|---|---:|---:|---:|---|---|
| slower in all pairs | `iceoryx2/ipc/api/has_samples@payload_bytes=4096` | 1.6 | 5.0 | +204.0 % | +175.0 % .. +316.7 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| slower in all pairs | `iceoryx2/ipc/api/receive@payload_bytes=4096` | 52.8 | 79.4 | +51.7 % | +48.9 % .. +53.3 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/ipc/api/receive@payload_bytes=5242880` | 53.2 | 81.0 | +53.6 % | +51.7 % .. +60.8 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/ipc/api/receive@payload_bytes=64` | 55.1 | 79.4 | +49.9 % | +42.8 % .. +51.2 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/ipc/api/send@payload_bytes=4096` | 33.5 | 46.4 | +38.6 % | +38.5 % .. +54.4 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/ipc/api/send@payload_bytes=5242880` | 33.7 | 47.6 | +43.6 % | +28.2 % .. +49.2 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/ipc/api/send@payload_bytes=64` | 32.2 | 46.8 | +45.8 % | +32.3 % .. +50.3 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/ipc/composite/LS@payload_bytes=4096` | 128.6 | 145.5 | +13.5 % | +12.7 % .. +13.6 % |  |
| slower in all pairs | `iceoryx2/ipc/composite/LS@payload_bytes=5242880` | 128.1 | 147.1 | +15.6 % | +10.5 % .. +15.7 % |  |
| slower in all pairs | `iceoryx2/ipc/composite/LS@payload_bytes=64` | 128.4 | 145.9 | +13.4 % | +11.5 % .. +14.8 % |  |
| slower in all pairs | `iceoryx2/ipc/composite/LSH@payload_bytes=4096` | 130.4 | 150.5 | +15.4 % | +14.2 % .. +16.2 % |  |
| slower in all pairs | `iceoryx2/ipc/composite/LSH@payload_bytes=5242880` | 130.7 | 151.6 | +17.0 % | +16.0 % .. +17.9 % |  |
| slower in all pairs | `iceoryx2/ipc/composite/LSH@payload_bytes=64` | 130.6 | 151.0 | +15.6 % | +15.5 % .. +15.7 % |  |
| slower in all pairs | `iceoryx2/ipc/composite/LSR@payload_bytes=4096` | 180.2 | 225.0 | +23.7 % | +22.6 % .. +24.9 % |  |
| slower in all pairs | `iceoryx2/ipc/composite/LSR@payload_bytes=5242880` | 181.1 | 227.1 | +26.7 % | +23.8 % .. +26.9 % |  |
| slower in all pairs | `iceoryx2/ipc/composite/LSR@payload_bytes=64` | 182.0 | 228.1 | +25.5 % | +21.6 % .. +26.0 % |  |
| slower in all pairs | `iceoryx2/local/api/receive@payload_bytes=4096` | 54.0 | 78.1 | +42.5 % | +39.2 % .. +44.6 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/local/api/receive@payload_bytes=5242880` | 56.2 | 77.8 | +37.6 % | +34.3 % .. +40.4 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/local/api/receive@payload_bytes=64` | 56.2 | 77.4 | +37.7 % | +33.2 % .. +42.5 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/local/api/send@payload_bytes=4096` | 30.6 | 44.1 | +39.5 % | +35.9 % .. +44.1 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/local/api/send@payload_bytes=5242880` | 31.6 | 43.5 | +37.6 % | +36.4 % .. +38.5 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/local/api/send@payload_bytes=64` | 31.5 | 42.6 | +39.7 % | +32.6 % .. +46.9 % | derived by subtracting two composite loops |
| slower in all pairs | `iceoryx2/local/composite/LS@payload_bytes=4096` | 125.7 | 142.8 | +13.4 % | +12.4 % .. +13.9 % |  |
| slower in all pairs | `iceoryx2/local/composite/LS@payload_bytes=5242880` | 125.9 | 141.6 | +13.2 % | +12.5 % .. +14.6 % |  |
| slower in all pairs | `iceoryx2/local/composite/LS@payload_bytes=64` | 125.8 | 141.7 | +13.8 % | +10.1 % .. +13.9 % |  |
| slower in all pairs | `iceoryx2/local/composite/LSH@payload_bytes=4096` | 127.9 | 146.0 | +14.9 % | +14.2 % .. +15.5 % |  |
| slower in all pairs | `iceoryx2/local/composite/LSH@payload_bytes=5242880` | 129.3 | 146.1 | +13.2 % | +12.3 % .. +14.1 % |  |
| slower in all pairs | `iceoryx2/local/composite/LSH@payload_bytes=64` | 127.4 | 146.1 | +14.7 % | +13.3 % .. +15.7 % |  |
| slower in all pairs | `iceoryx2/local/composite/LSR@payload_bytes=4096` | 181.1 | 220.9 | +21.0 % | +20.9 % .. +22.0 % |  |
| slower in all pairs | `iceoryx2/local/composite/LSR@payload_bytes=5242880` | 182.5 | 218.5 | +20.8 % | +19.2 % .. +20.9 % |  |
| slower in all pairs | `iceoryx2/local/composite/LSR@payload_bytes=64` | 182.0 | 218.7 | +20.2 % | +18.6 % .. +20.2 % |  |
| slower in all pairs | `lola/LolaAllocateSendBenchmarkFixture/AllocateSend` | 258.9 | 293.3 | +13.8 % | +13.0 % .. +14.2 % |  |
| slower in all pairs | `lola/LolaAllocateSendManualTimeBenchmarkFixture/AllocateOnly` | 88.3 | 115.4 | +30.4 % | +29.8 % .. +30.9 % |  |
| faster in all pairs | `lola/LolaGetNumNewSamplesAvailableBenchmarkFixture/GetNumNewSamplesAvailable` | 118.6 | 110.1 | -6.3 % | -7.7 % .. -6.0 % |  |
| mixed | `iceoryx2/ipc/api/has_samples@payload_bytes=64` | 1.8 | 5.3 | +122.2 % | +20.5 % .. +294.4 % | derived LSH - LS, close to the noise floor; only a doubling is flagged; below 1.0 ns absolute |
| mixed | `iceoryx2/ipc/composite/L@payload_bytes=4096` | 95.6 | 99.7 | +4.3 % | +1.1 % .. +5.3 % |  |
| mixed | `iceoryx2/local/api/has_samples@payload_bytes=4096` | 2.8 | 4.2 | +50.0 % | +2.9 % .. +400.0 % | derived LSH - LS, close to the noise floor; only a doubling is flagged; below 1.0 ns absolute |
| mixed | `iceoryx2/local/api/has_samples@payload_bytes=5242880` | 1.8 | 4.5 | +181.2 % | -12.8 % .. +238.9 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| mixed | `iceoryx2/local/api/has_samples@payload_bytes=64` | 2.0 | 4.5 | +110.0 % | +104.5 % .. +410.0 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
| mixed | `iceoryx2/local/composite/L@payload_bytes=4096` | 94.1 | 99.0 | +5.1 % | +3.7 % .. +5.4 % |  |
| mixed | `iceoryx2/local/composite/L@payload_bytes=5242880` | 93.1 | 97.1 | +5.4 % | +4.3 % .. +5.6 % |  |
| same | `iceoryx2/ipc/api/loan@payload_bytes=4096` | 95.6 | 99.7 | +4.3 % | +1.1 % .. +5.3 % | derived by subtracting two composite loops |
| same | `iceoryx2/ipc/api/loan@payload_bytes=5242880` | 96.0 | 99.5 | +3.2 % | +3.1 % .. +3.9 % | derived by subtracting two composite loops |
| same | `iceoryx2/ipc/api/loan@payload_bytes=64` | 96.1 | 99.3 | +3.3 % | +1.7 % .. +4.4 % | derived by subtracting two composite loops |
| same | `iceoryx2/ipc/composite/L@payload_bytes=5242880` | 96.0 | 99.5 | +3.2 % | +3.1 % .. +3.9 % |  |
| same | `iceoryx2/ipc/composite/L@payload_bytes=64` | 96.1 | 99.3 | +3.3 % | +1.7 % .. +4.4 % |  |
| same | `iceoryx2/local/api/loan@payload_bytes=4096` | 94.1 | 99.0 | +5.1 % | +3.7 % .. +5.4 % | derived by subtracting two composite loops |
| same | `iceoryx2/local/api/loan@payload_bytes=5242880` | 93.1 | 97.1 | +5.4 % | +4.3 % .. +5.6 % | derived by subtracting two composite loops |
| same | `iceoryx2/local/api/loan@payload_bytes=64` | 94.9 | 99.1 | +4.3 % | +1.6 % .. +4.6 % | derived by subtracting two composite loops |
| same | `iceoryx2/local/composite/L@payload_bytes=64` | 94.9 | 99.1 | +4.3 % | +1.6 % .. +4.6 % |  |
| same | `lola/LolaAllocateSendManualTimeBenchmarkFixture/SendOnly` | 70.9 | 71.7 | +2.4 % | +0.5 % .. +2.4 % | below 1.0 ns absolute |
| same | `lola/LolaEventLatencyBenchmarkFixture/EventDeliveryLatency` | 13,958.4 | 13,841.1 | -0.7 % | -1.6 % .. +0.1 % |  |
| same | `lola/LolaEventLatencyBenchmarkFixture/EventDeliveryLatency/one_way_delivery_ns` | 11,689.2 | 11,589.6 | -0.9 % | -1.6 % .. +0.2 % |  |
| same | `lola/LolaGetNewSamplesBenchmarkFixture/GetNewSamples` | 151.2 | 151.1 | -0.5 % | -2.1 % .. +1.8 % |  |
| same | `lola/LolaMethodCallBenchmarkFixture/MethodCallRoundTrip` | 143.7 | 136.6 | -4.7 % | -5.7 % .. -3.4 % |  |
| same | `lola/LolaSetReceiveHandlerBenchmarkFixture/SetAndUnsetReceiveHandler` | 464.0 | 470.5 | +0.9 % | +0.6 % .. +1.4 % |  |
| same | `lola/LolaSetReceiveHandlerBenchmarkFixture/SetReceiveHandler` | 420.1 | 423.1 | +0.8 % | +0.7 % .. +1.0 % |  |
| incomplete | `iceoryx2/ipc/api/has_samples@payload_bytes=5242880` | 1.2 | 6.3 | +274.2 % | +123.3 % .. +425.0 % | derived LSH - LS, close to the noise floor; only a doubling is flagged |
