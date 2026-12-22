# main-revert-ece42e28 vs main: 3 interleaved pairs

Pairs: `revert-r1-main` / `revert-r1-main-revert-ece42e28`; `revert-r2-main` / `revert-r2-main-revert-ece42e28`; `revert-r3-main` / `revert-r3-main-revert-ece42e28`

Metric: median ns. A difference counts in a pair when it is outside max(5 %, 2 x cv) or the per-benchmark rule in thresholds.json.

**2 faster in all pairs, 2 same**

| Verdict | Benchmark | main ns | main-revert-ece42e28 ns | Change (median) | Range over pairs | Note |
|---|---|---:|---:|---:|---|---|
| faster in all pairs | `lola/LolaAllocateSendBenchmarkFixture/AllocateSend` | 288.3 | 265.7 | -7.8 % | -9.1 % .. -6.7 % |  |
| faster in all pairs | `lola/LolaAllocateSendManualTimeBenchmarkFixture/AllocateOnly` | 114.6 | 92.6 | -19.3 % | -20.2 % .. -17.4 % |  |
| same | `lola/LolaAllocateSendManualTimeBenchmarkFixture/SendOnly` | 72.0 | 70.9 | -1.3 % | -2.9 % .. -0.9 % | below 1.0 ns absolute |
| same | `lola/LolaGetNumNewSamplesAvailableBenchmarkFixture/GetNumNewSamplesAvailable` | 109.5 | 109.4 | -0.0 % | -0.9 % .. +1.5 % | below 1.0 ns absolute |
