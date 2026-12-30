# Results

## 22 Dec 2026: LoLa v0.7.0 (S-CORE 1.0) and iceoryx2 0.5.0 on a laptop

WSL2, x86_64, 24 logical cores, mains power, load average 0.01 before the run. 3 rounds of 20 s per case, libraries
alternating. No lost, unsent or damaged samples in any case. Maximum values include virtual machine delays.

Latency in microseconds, LoLa / iceoryx2:

| Case | Topic | P50 | P95 | P99 | Max |
|---|---|---:|---:|---:|---:|
| idle | camera | 205 / 233 | 381 / 368 | 540 / 502 | 1,463 / 756 |
| idle | radar | 150 / 178 | 339 / 295 | 418 / 368 | 1,016 / 864 |
| idle | state | 183 / 193 | 298 / 299 | 374 / 372 | 2,634 / 2,286 |
| idle | diag | 95.5 / 89.9 | 260 / 245 | 365 / 349 | 1,736 / 734 |
| busy | camera | 55.7 / 66.4 | 2,548 / 3,623 | 4,341 / 4,711 | 7,765 / 10,535 |
| busy | radar | 40.2 / 38.3 | 298 / 95.0 | 3,374 / 1,890 | 5,268 / 4,714 |
| busy | state | 28.9 / 23.0 | 388 / 69.5 | 3,316 / 1,694 | 11,988 / 11,192 |
| busy | diag | 17.4 / 12.7 | 303 / 101 | 3,920 / 1,573 | 5,979 / 5,612 |

With a slow recorder, or while the display was down, the other subscribers saw idle-like figures (P99 at most
0.51 ms) with both libraries.

First data after a restart, in ms per round:

| Restarted process | LoLa | iceoryx2 |
|---|---|---|
| display (subscriber) | 32.7, 15.6, 17.3 | 28.5, 25.2, 30.4 |
| radar publisher, seen by perception | 56.4, 55.5, 56.3 | 11.0, 11.5, 9.8 |

The LoLa figure for the publisher is about one radar period (50 ms) longer, and its largest radar latency in that
case is 50.8 ms. The likely reason: subscribers renew their receive handler only after they notice the restart, so
the first sample raises no wake-up and is picked up with the second. It was not lost. This was not traced further.
