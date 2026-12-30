# communication 0.8.0 against S-CORE 1.0: pass

Target github-arm64, 3 rounds. 2 accepted, 8 ok.
Control (reference measured twice): 0 false alarms in 58 benchmarks, typical worst round 0.3 % off.

| Status | Benchmark | Reference ns | Candidate ns | Change | Range over rounds | Control | Reason |
|---|---|---:|---:|---:|---|---:|---|
| accepted | `lola/LolaAllocateSendBenchmarkFixture/AllocateSend` | 204.2 | 216.2 | +5.8 % | +5.5 % .. +6.0 % | -0.4 % | Commit ece42e28 (explicit SamplePtr constructors) makes Allocate() slower |
| accepted | `lola/LolaAllocateSendManualTimeBenchmarkFixture/AllocateOnly` | 106.7 | 119.7 | +12.1 % | +12.1 % .. +12.2 % | +0.0 % | Commit ece42e28 (explicit SamplePtr constructors) makes Allocate() slower |
| ok | `lola/LolaAllocateSendManualTimeBenchmarkFixture/SendOnly` | 75.4 | 72.9 | -3.3 % | -3.3 % .. -3.3 % | -0.5 % |  |
| ok | `lola/LolaEventLatencyBenchmarkFixture/EventDeliveryLatency` | 11,107.5 | 11,085.0 | +0.3 % | -0.3 % .. +0.3 % | +0.1 % |  |
| ok | `lola/LolaEventLatencyBenchmarkFixture/EventDeliveryLatency/one_way_delivery_ns` | 9,071.4 | 9,031.9 | -0.0 % | -0.5 % .. +0.1 % | -0.0 % |  |
| ok | `lola/LolaGetNewSamplesBenchmarkFixture/GetNewSamples` | 146.1 | 146.0 | -0.1 % | -0.2 % .. -0.1 % | +0.5 % | below 1.0 ns absolute |
| ok | `lola/LolaGetNumNewSamplesAvailableBenchmarkFixture/GetNumNewSamplesAvailable` | 92.2 | 92.5 | +0.4 % | +0.3 % .. +0.4 % | -0.0 % | below 1.0 ns absolute |
| ok | `lola/LolaMethodCallBenchmarkFixture/MethodCallRoundTrip` | 139.1 | 139.1 | +0.0 % | -0.0 % .. +0.1 % | -0.7 % | below 1.0 ns absolute |
| ok | `lola/LolaSetReceiveHandlerBenchmarkFixture/SetAndUnsetReceiveHandler` | 515.2 | 516.8 | +0.3 % | +0.2 % .. +0.5 % | -0.0 % |  |
| ok | `lola/LolaSetReceiveHandlerBenchmarkFixture/SetReceiveHandler` | 469.3 | 470.5 | +0.3 % | +0.2 % .. +0.3 % | +0.6 % |  |
