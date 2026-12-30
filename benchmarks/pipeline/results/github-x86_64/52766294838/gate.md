# communication 0.8.0 against S-CORE 1.0: pass

Target github-x86_64, 3 rounds. 1 accepted, 9 ok.
Control (reference measured twice): 0 false alarms in 58 benchmarks, typical worst round 0.7 % off.

| Status | Benchmark | Reference ns | Candidate ns | Change | Range over rounds | Control | Reason |
|---|---|---:|---:|---:|---|---:|---|
| accepted | `lola/LolaAllocateSendManualTimeBenchmarkFixture/AllocateOnly` | 88.1 | 101.0 | +14.8 % | +14.6 % .. +15.1 % | +0.0 % | Commit ece42e28 (explicit SamplePtr constructors) makes Allocate() slower |
| ok | `lola/LolaAllocateSendBenchmarkFixture/AllocateSend` | 253.8 | 262.4 | +3.3 % | +3.0 % .. +5.0 % | -0.1 % |  |
| ok | `lola/LolaAllocateSendManualTimeBenchmarkFixture/SendOnly` | 65.6 | 65.8 | +0.3 % | +0.2 % .. +0.6 % | -0.0 % | below 1.0 ns absolute |
| ok | `lola/LolaEventLatencyBenchmarkFixture/EventDeliveryLatency` | 12,029.3 | 12,064.7 | +0.3 % | -0.1 % .. +2.6 % | +0.1 % |  |
| ok | `lola/LolaEventLatencyBenchmarkFixture/EventDeliveryLatency/one_way_delivery_ns` | 9,843.3 | 9,848.3 | +0.1 % | -0.4 % .. +2.3 % | -0.0 % |  |
| ok | `lola/LolaGetNewSamplesBenchmarkFixture/GetNewSamples` | 163.7 | 175.1 | +7.0 % | +6.0 % .. +7.5 % | -0.2 % |  |
| ok | `lola/LolaGetNumNewSamplesAvailableBenchmarkFixture/GetNumNewSamplesAvailable` | 119.1 | 120.0 | +0.7 % | +0.6 % .. +1.0 % | -0.0 % | below 1.0 ns absolute |
| ok | `lola/LolaMethodCallBenchmarkFixture/MethodCallRoundTrip` | 130.7 | 130.2 | -0.5 % | -0.7 % .. +0.7 % | -0.5 % | below 1.0 ns absolute |
| ok | `lola/LolaSetReceiveHandlerBenchmarkFixture/SetAndUnsetReceiveHandler` | 465.3 | 463.7 | -0.4 % | -0.8 % .. +1.9 % | +0.9 % |  |
| ok | `lola/LolaSetReceiveHandlerBenchmarkFixture/SetReceiveHandler` | 417.5 | 419.0 | +0.3 % | -0.3 % .. +2.8 % | +1.3 % |  |
