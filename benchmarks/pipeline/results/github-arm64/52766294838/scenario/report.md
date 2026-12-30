# Vehicle scenario results

```
uname: Linux 7.0.0-1020-azure aarch64
cores: 4
duration_s: 20
hold_ms: 200
prefix: 
loadavg_before: 2.63 1.05 0.41 1/271 6950
```

## Idle machine

| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |
|---|---|---:|---:|---:|---:|---:|---:|
| camera | lola | 55.2 | 69.6 | 76.5 | 228 | 0 of 3150 | 0 |
| camera | iceoryx2 | 36.5 | 49.7 | 54.9 | 212 | 0 of 3150 | 0 |
| radar | lola | 38.6 | 57.0 | 60.3 | 66.6 | 0 of 1400 | 0 |
| radar | iceoryx2 | 33.4 | 44.1 | 48.2 | 175 | 0 of 1400 | 0 |
| state | lola | 24.4 | 36.8 | 54.3 | 1,621 | 0 of 105000 | 0 |
| state | iceoryx2 | 15.4 | 25.9 | 44.2 | 424 | 0 of 105000 | 0 |
| diag | lola | 6.2 | 38.0 | 82.8 | 141 | 0 of 11200 | 0 |
| diag | iceoryx2 | 24.0 | 118 | 143 | 178 | 0 of 11200 | 0 |

## One busy loop per core

| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |
|---|---|---:|---:|---:|---:|---:|---:|
| camera | lola | 226 | 1,554 | 2,567 | 4,117 | 0 of 3150 | 0 |
| camera | iceoryx2 | 190 | 1,314 | 2,712 | 3,508 | 0 of 3150 | 0 |
| radar | lola | 323 | 668 | 2,314 | 3,733 | 0 of 1400 | 0 |
| radar | iceoryx2 | 27.6 | 47.3 | 57.4 | 2,894 | 0 of 1400 | 0 |
| state | lola | 609 | 1,514 | 2,608 | 4,545 | 0 of 105000 | 0 |
| state | iceoryx2 | 24.4 | 48.3 | 412 | 3,287 | 0 of 105000 | 0 |
| diag | lola | 410 | 678 | 1,553 | 2,445 | 0 of 11200 | 0 |
| diag | iceoryx2 | 22.8 | 93.2 | 126 | 3,026 | 0 of 11200 | 0 |

## Slow recorder (figures of the others)

| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |
|---|---|---:|---:|---:|---:|---:|---:|
| camera | lola | 47.0 | 60.2 | 63.7 | 104 | 0 of 2100 | 0 |
| camera | iceoryx2 | 39.7 | 139 | 156 | 195 | 0 of 2100 | 0 |
| radar | lola | 33.4 | 50.8 | 79.5 | 92.0 | 0 of 700 | 0 |
| radar | iceoryx2 | 31.1 | 45.1 | 144 | 161 | 0 of 700 | 0 |
| state | lola | 20.6 | 28.9 | 44.0 | 450 | 0 of 70000 | 0 |
| state | iceoryx2 | 15.0 | 21.5 | 33.7 | 865 | 0 of 70000 | 0 |
| diag | lola | 4.8 | 31.6 | 47.7 | 91.0 | 0 of 5600 | 0 |
| diag | iceoryx2 | 20.9 | 82.8 | 145 | 190 | 0 of 5600 | 0 |

## Display killed and restarted (figures of the others)

| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |
|---|---|---:|---:|---:|---:|---:|---:|
| camera | lola | 42.0 | 64.3 | 69.5 | 147 | 0 of 2100 | 0 |
| camera | iceoryx2 | 33.3 | 48.4 | 54.6 | 207 | 0 of 2100 | 0 |
| radar | lola | 37.6 | 55.0 | 60.4 | 69.2 | 0 of 1400 | 0 |
| radar | iceoryx2 | 31.6 | 42.4 | 46.3 | 52.2 | 0 of 1400 | 0 |
| state | lola | 24.6 | 37.2 | 56.6 | 1,189 | 0 of 105000 | 0 |
| state | iceoryx2 | 15.5 | 25.6 | 42.1 | 826 | 0 of 105000 | 0 |
| diag | lola | 6.1 | 36.3 | 88.9 | 136 | 0 of 11200 | 0 |
| diag | iceoryx2 | 7.7 | 41.5 | 53.1 | 99.0 | 0 of 11200 | 0 |

- lola: display received data again after (ms, per round): 13.5, 17.3
- iceoryx2: display received data again after (ms, per round): 26.1, 28.7

## Radar publisher killed and restarted

| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |
|---|---|---:|---:|---:|---:|---:|---:|
| camera | lola | 54.6 | 69.5 | 76.3 | 420 | 0 of 3150 | 0 |
| camera | iceoryx2 | 32.1 | 44.3 | 51.3 | 294 | 0 of 3150 | 0 |
| radar | lola | 39.2 | 59.5 | 71.8 | 50,325 | 0 of 924 | 0 |
| radar | iceoryx2 | 33.3 | 44.0 | 47.5 | 158 | 0 of 922 | 0 |
| state | lola | 24.9 | 35.5 | 56.8 | 1,030 | 0 of 105000 | 0 |
| state | iceoryx2 | 15.4 | 25.1 | 37.0 | 1,328 | 0 of 105000 | 0 |
| diag | lola | 6.0 | 37.6 | 59.0 | 144 | 0 of 11200 | 0 |
| diag | iceoryx2 | 8.1 | 42.9 | 53.8 | 81.0 | 0 of 11200 | 0 |

- lola: perception received data again after (ms, per round): 52.5, 52.5
- lola: recorder received data again after (ms, per round): 52.6, 52.7
- iceoryx2: perception received data again after (ms, per round): 5.1, 5.2
- iceoryx2: recorder received data again after (ms, per round): 5.1, 5.1
