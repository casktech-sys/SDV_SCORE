# ece42e28 vs bee347a0: 3 interleaved pairs

Pairs: `bisect-r1-bee347a0` / `bisect-r1-ece42e28`; `bisect-r2-bee347a0` / `bisect-r2-ece42e28`; `bisect-r3-bee347a0` / `bisect-r3-ece42e28`

Metric: median ns. A difference counts in a pair when it is outside max(5 %, 2 x cv) or the per-benchmark rule in thresholds.json.

**2 slower in all pairs, 2 same**

| Verdict | Benchmark | bee347a0 ns | ece42e28 ns | Change (median) | Range over pairs | Note |
|---|---|---:|---:|---:|---|---|
| slower in all pairs | `lola/LolaAllocateSendBenchmarkFixture/AllocateSend` | 262.1 | 288.2 | +8.7 % | +7.7 % .. +11.4 % |  |
| slower in all pairs | `lola/LolaAllocateSendManualTimeBenchmarkFixture/AllocateOnly` | 92.0 | 117.3 | +26.9 % | +25.5 % .. +28.9 % |  |
| same | `lola/LolaAllocateSendManualTimeBenchmarkFixture/SendOnly` | 69.7 | 71.4 | +2.1 % | +1.2 % .. +3.9 % |  |
| same | `lola/LolaGetNumNewSamplesAvailableBenchmarkFixture/GetNumNewSamplesAvailable` | 109.9 | 110.7 | +0.7 % | -2.1 % .. +2.3 % |  |
