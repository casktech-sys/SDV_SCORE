# Vehicle scenario results

```
uname: Linux 7.0.0-1020-azure x86_64
cores: 4
duration_s: 20
hold_ms: 200
prefix: 
loadavg_before: 3.39 1.23 0.50 1/251 6582
```

## Idle machine

| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |
|---|---|---:|---:|---:|---:|---:|---:|
| camera | lola | 39.9 | 65.4 | 91.2 | 559 | 0 of 3150 | 0 |
| camera | iceoryx2 | 28.6 | 45.9 | 57.5 | 366 | 0 of 3150 | 0 |
| radar | lola | 27.4 | 52.4 | 59.3 | 75.3 | 0 of 1400 | 0 |
| radar | iceoryx2 | 24.8 | 34.0 | 39.7 | 58.0 | 0 of 1400 | 0 |
| state | lola | 27.7 | 45.5 | 66.7 | 2,020 | 0 of 105000 | 0 |
| state | iceoryx2 | 20.0 | 32.1 | 47.8 | 2,490 | 0 of 105000 | 0 |
| diag | lola | 11.1 | 112 | 166 | 234 | 0 of 11200 | 0 |
| diag | iceoryx2 | 6.2 | 31.3 | 43.5 | 79.6 | 0 of 11200 | 0 |

## One busy loop per core

| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |
|---|---|---:|---:|---:|---:|---:|---:|
| camera | lola | 380 | 1,779 | 2,725 | 4,412 | 0 of 3150 | 0 |
| camera | iceoryx2 | 283 | 2,759 | 3,354 | 4,016 | 0 of 3150 | 0 |
| radar | lola | 529 | 1,020 | 1,922 | 3,963 | 0 of 1400 | 0 |
| radar | iceoryx2 | 17.8 | 41.7 | 46.2 | 2,374 | 0 of 1400 | 0 |
| state | lola | 392 | 1,005 | 2,389 | 5,841 | 0 of 105000 | 0 |
| state | iceoryx2 | 16.1 | 404 | 1,003 | 3,404 | 0 of 105000 | 0 |
| diag | lola | 457 | 591 | 1,462 | 2,920 | 0 of 11200 | 0 |
| diag | iceoryx2 | 11.3 | 82.3 | 576 | 2,787 | 0 of 11200 | 0 |

## Slow recorder (figures of the others)

| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |
|---|---|---:|---:|---:|---:|---:|---:|
| camera | lola | 36.7 | 50.6 | 57.9 | 70.7 | 0 of 2100 | 0 |
| camera | iceoryx2 | 28.0 | 44.6 | 50.4 | 64.8 | 0 of 2100 | 0 |
| radar | lola | 27.2 | 42.4 | 48.3 | 77.7 | 0 of 700 | 0 |
| radar | iceoryx2 | 32.3 | 48.6 | 59.3 | 63.8 | 0 of 700 | 0 |
| state | lola | 20.4 | 31.8 | 44.9 | 595 | 0 of 70000 | 0 |
| state | iceoryx2 | 17.8 | 29.6 | 36.7 | 775 | 0 of 70000 | 0 |
| diag | lola | 7.3 | 30.6 | 47.2 | 123 | 0 of 5600 | 0 |
| diag | iceoryx2 | 10.5 | 39.9 | 52.0 | 67.8 | 0 of 5600 | 0 |

## Display killed and restarted (figures of the others)

| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |
|---|---|---:|---:|---:|---:|---:|---:|
| camera | lola | 38.4 | 59.8 | 72.7 | 376 | 0 of 2100 | 0 |
| camera | iceoryx2 | 28.6 | 50.1 | 158 | 360 | 0 of 2100 | 0 |
| radar | lola | 29.9 | 45.6 | 54.7 | 107 | 0 of 1400 | 0 |
| radar | iceoryx2 | 26.6 | 41.8 | 47.7 | 75.4 | 0 of 1400 | 0 |
| state | lola | 23.1 | 38.5 | 59.0 | 1,942 | 0 of 105000 | 0 |
| state | iceoryx2 | 19.3 | 32.1 | 40.4 | 923 | 0 of 105000 | 0 |
| diag | lola | 9.8 | 104 | 162 | 255 | 0 of 11200 | 0 |
| diag | iceoryx2 | 6.0 | 26.6 | 37.3 | 126 | 0 of 11200 | 0 |

- lola: display received data again after (ms, per round): 20.1, 22.8
- iceoryx2: display received data again after (ms, per round): 21.4, 24.6

## Radar publisher killed and restarted

| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |
|---|---|---:|---:|---:|---:|---:|---:|
| camera | lola | 40.6 | 57.7 | 65.9 | 436 | 0 of 3150 | 0 |
| camera | iceoryx2 | 32.6 | 51.2 | 89.2 | 458 | 0 of 3150 | 0 |
| radar | lola | 31.7 | 69.4 | 89.4 | 50,258 | 0 of 922 | 0 |
| radar | iceoryx2 | 25.8 | 39.8 | 47.6 | 157 | 0 of 920 | 0 |
| state | lola | 22.9 | 38.4 | 64.2 | 2,497 | 0 of 105000 | 0 |
| state | iceoryx2 | 19.5 | 31.4 | 39.9 | 1,244 | 0 of 105000 | 0 |
| diag | lola | 14.9 | 102 | 150 | 249 | 0 of 11200 | 0 |
| diag | iceoryx2 | 5.5 | 27.5 | 36.3 | 48.9 | 0 of 11200 | 0 |

- lola: perception received data again after (ms, per round): 52.2, 52.3
- lola: recorder received data again after (ms, per round): 52.3, 52.4
- iceoryx2: perception received data again after (ms, per round): 5.0, 4.8
- iceoryx2: recorder received data again after (ms, per round): 5.0, 4.8
