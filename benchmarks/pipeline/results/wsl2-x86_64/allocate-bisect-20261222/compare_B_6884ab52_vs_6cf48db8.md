# 6884ab52 vs 6cf48db8: 3 interleaved pairs

Pairs: `bisect-r1-6cf48db8` / `bisect-r1-6884ab52`; `bisect-r2-6cf48db8` / `bisect-r2-6884ab52`; `bisect-r3-6cf48db8` / `bisect-r3-6884ab52`

Metric: median ns. A difference counts in a pair when it is outside max(5 %, 2 x cv) or the per-benchmark rule in thresholds.json.

**1 mixed, 3 same**

| Verdict | Benchmark | 6cf48db8 ns | 6884ab52 ns | Change (median) | Range over pairs | Note |
|---|---|---:|---:|---:|---|---|
| mixed | `lola/LolaGetNumNewSamplesAvailableBenchmarkFixture/GetNumNewSamplesAvailable` | 118.9 | 110.6 | -6.3 % | -7.6 % .. -4.9 % |  |
| same | `lola/LolaAllocateSendBenchmarkFixture/AllocateSend` | 256.8 | 250.0 | -3.3 % | -3.6 % .. +1.8 % |  |
| same | `lola/LolaAllocateSendManualTimeBenchmarkFixture/AllocateOnly` | 88.0 | 88.5 | -0.1 % | -0.3 % .. +2.5 % |  |
| same | `lola/LolaAllocateSendManualTimeBenchmarkFixture/SendOnly` | 69.9 | 69.6 | -0.5 % | -2.6 % .. -0.4 % | below 1.0 ns absolute |
