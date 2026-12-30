# Adding a benchmark, a library or a machine

Everything after the parser works on one result format: an id such as `lola/Fixture/AllocateOnly`
and a list of times in nanoseconds. If your numbers arrive in that format, the database, the gate,
the history and the dashboard need no change.

## A new LoLa benchmark

1. Write it with Google Benchmark next to the others in
   `score/mw/com/performance_benchmarks/api_microbenchmarks` and add the patch to
   `../lola-iceoryx2/patches/communication`.
2. Add the name of the binary to `[lola] benchmarks` in [`config.toml`](config.toml).

It appears in the gate and in the dashboard with the next run. A better name for the page goes into
`SHORT` in [`dashboard.py`](dashboard.py).

## A new iceoryx2 value

Print it from the benchmark binary in the same layout as the other values, and add its name to `_API`
in `parse_iceoryx2_results.py`. For criterion benchmarks use
`normalize.py --criterion DIR`.

## A pair for the library comparison

Add a line to `PAIRS` in [`compare_libraries.py`](compare_libraries.py): API, LoLa benchmark,
iceoryx2 benchmark, and a note on what differs. If both do the same work, add the API to
`LIKE_FOR_LIKE` in `dashboard.py`. Otherwise the page shows it under "Different work".

## Another library, for example Zenoh or vsomeip

1. Write a parser that returns a list of `benchlib.make_result("zenoh", "publish", samples=[...])`.
   [`parse_iceoryx2_results.py`](parse_iceoryx2_results.py) is the shortest example.
2. Call it in `normalize_dir()` in [`normalize.py`](normalize.py) for your file names.
3. Start the binary in [`run_benchmarks.sh`](run_benchmarks.sh), next to the iceoryx2 block.

The gate and the database take any library name. The library comparison and the load scenario on
the dashboard are made for two libraries and need a new column.

## A known slowdown

If a slowdown is understood and accepted, add it to `[[gate.accepted]]` in `config.toml` with the
version, an upper limit and the reason. The gate then passes, but the dashboard keeps showing it.
A larger slowdown, or the same one in the next version, fails again.

## Limits

`baseline/thresholds.json` holds the noise band: 5 % by default, wider for values that are derived
by subtraction. Rules match the result id.

Below `min_change` in `config.toml` (10 %) a slowdown is only marked "Watch" and does not stop the change.

## Another machine

- With a shell and Python: `bash full_run.sh my-machine`.
- A board without them: the benchmarks run over ssh or adb. Set `TARGET=user@board` and
  `TARGET_NAME=my-board` for `ab_run.sh`. See "Targets and board mode" in the [README](README.md).
- A name for the page goes into `TARGETS` in `dashboard.py`.

Results of folders named `qdc-*` never reach the database or the dashboard, because Qualcomm Device
Cloud results are confidential.
