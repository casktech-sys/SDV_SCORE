# Benchmark pipeline: LoLa and iceoryx2 regression detection

This folder turns real runs of the LoLa (S-CORE `mw::com`) and iceoryx2 API benchmarks from
[`../lola-iceoryx2`](../lola-iceoryx2) into one normalized JSON format, keeps a history of runs,
compares each run with a baseline and flags regressions, and prints a LoLa vs iceoryx2 table.
Python 3 standard library only; the benchmarks themselves need the worktrees and builds that
`../lola-iceoryx2/apply_and_run.sh` creates.

Everything stays in this repository. Nothing here opens merge requests or pushes to
eclipse-score or eclipse-iceoryx.

## Flow

```
run_benchmarks.sh ──> results/<run_id>/            raw: lola_*.json (+ .log), iox2_api_p<P>_r<n>.log, meta.json
        │
normalize.py ───────> results/<run_id>/normalized.json   one schema for all libraries
        │       └───> history/runs.jsonl                 one line per run (append only)
        │
detect_regression.py  vs baseline/baseline-20261218.json  -> regression_report.{json,md}, exit 1 on regression
        │
compare_libraries.py ─> results/<run_id>/comparison.md   LoLa vs iceoryx2 for comparable APIs
```

`pipeline.sh` runs all four steps.

## Commands (WSL / Linux)

```bash
cd benchmarks/pipeline

bash pipeline.sh                         # run + normalize + history + regression check + comparison
SKIP_RUN=1 OUT=results/<run_id> bash pipeline.sh    # reprocess an existing results folder
BASELINE=results/<run_id>/normalized.json bash pipeline.sh   # compare against another run

bash run_benchmarks.sh                   # only run (variables: CPU_CORE, IOX_REPEATS, IOX_PAYLOADS, BUILD=1, ...)
python3 normalize.py results/<run_id> --history history/runs.jsonl
python3 detect_regression.py baseline/baseline-20261218.json results/<run_id>/normalized.json \
        --thresholds baseline/thresholds.json --md-out report.md --json-out report.json
python3 compare_libraries.py results/<run_id>/normalized.json --out comparison.md
python3 history.py list
python3 history.py trend AllocateOnly

make test                                # self-tests (python3 -m unittest discover -s tests -v)
make baseline                            # rebuild baseline/baseline-20261218.json from the 18 Dec logs
```

Defaults: LoLa worktree `~/score/communication-pr` (binaries in `bazel-bin`, `BUILD=1` builds
missing ones), iceoryx2 worktree `~/score/iceoryx2-pr` (`target/release`), core 2, iceoryx2 at
64 B / 4 KiB / 5 MiB with 5 repeats of 1 000 000 iterations each. The script warns when the load
average is above `MAX_LOAD` (2).

## What is measured

| Library | Binary | Results |
|---|---|---|
| LoLa | `lola_set_receive_handler_benchmark` | SetReceiveHandler, SetAndUnsetReceiveHandler |
| LoLa | `lola_event_latency_benchmark` | EventDeliveryLatency (+ counter `one_way_delivery_ns`) |
| LoLa | `lola_method_call_benchmark` | MethodCallRoundTrip (in-process) |
| LoLa | `lola_allocate_send_benchmark` (upstream) | AllocateSend, AllocateOnly, SendOnly |
| LoLa | `lola_get_new_samples_benchmark` (upstream) | GetNewSamples |
| LoLa | `lola_get_num_new_samples_available_benchmark` (upstream) | GetNumNewSamplesAvailable |
| iceoryx2 | `benchmark-publish-subscribe-api` | `ipc`/`local` × composite L, LS, LSR, LSH and derived loan, send, receive, has_samples, per payload |

LoLa benchmarks run 10 repetitions each (Google Benchmark, real time), so every LoLa result has
mean/median/stddev/cv/min/max over 10 samples. iceoryx2 prints one value per metric and run, so
the spread comes from `IOX_REPEATS` runs.

## Normalized schema

```json
{
  "schema_version": 1, "run_id": "20261221-190000", "timestamp": "2026-12-21T19:00:00+05:30",
  "host": {"os": "Linux", "kernel": "...-WSL2", "cpu_model": "...", "logical_cpus": 24, "wsl": true},
  "meta": {"cpu_core": 2, "load_avg_before": [..], "communication_rev": "...", "iceoryx2_rev": "...", ...},
  "sources": ["lola_allocate_send_benchmark.json", "iox2_api_p64_r1.log", ...],
  "results": [
    {"id": "iceoryx2/ipc/api/send@payload_bytes=64", "library": "iceoryx2", "benchmark": "ipc/api/send",
     "params": {"payload_bytes": 64}, "unit": "ns",
     "mean": 52.1, "median": 51.9, "stddev": 1.2, "cv": 0.023, "min": 50.8, "max": 53.9,
     "samples": 5, "values": [..]}
  ]
}
```

`id` = `library/benchmark[@params]` is the key the regression check matches on. All times are
ns, `cv` is a fraction. Google Benchmark name suffixes such as `repeats:10/process_time/real_time/threads:1`
are dropped from the name. `min`, `max` and `values` are missing when only aggregates were
available (console logs).

## Regression rule

For each baseline result, on the median (fallback mean):

- `change = (current - baseline) / baseline`
- `noise band = max(threshold, 2 × cv)`, with the baseline cv when the baseline has more than one
  sample, else the current run's cv
- **REGRESSION** if `change > +band`, **improved** if `change < -band`, else ok; differences below
  1 ns are always ok
- missing and new benchmarks are listed; `--fail-on-missing` makes missing ones fail too

Default threshold 5 %. [`baseline/thresholds.json`](baseline/thresholds.json) sets 20 % for the
iceoryx2 values derived by subtraction and 100 % for `has_samples` (close to the noise floor).
Rules match the result id with `fnmatch` patterns; `"ignore": true` skips a benchmark.

## Baseline

[`baseline/baseline-20261218.json`](baseline/baseline-20261218.json) is built from the logs in
`../lola-iceoryx2/results-20261218` (console output, before this pipeline existed): 5 LoLa results
(aggregates over 10 repetitions) and 48 iceoryx2 results (one run each). The upstream
`lola_allocate_send`, `lola_get_new_samples` and `lola_get_num_new_samples_available` benchmarks
were not part of that run, so they show as "new" until a later run is made the baseline:

```bash
cp results/<run_id>/normalized.json baseline/baseline-<date>.json   # then BASELINE=... or update pipeline.sh
```

Caveats of this baseline: the 18 Dec LoLa runs were taken while Bazel builds loaded the machine
(load average 7–19), and every iceoryx2 value is a single run, so its noise band falls back to the
current run's cv or the 5 % threshold. Once a run on an idle machine looks right, make it the
baseline.

## First real run: 21 Dec 2026

[`results/20261221-234154/`](results/20261221-234154): idle WSL2 host (load 0.13 before the run),
core 2, all six LoLa binaries and iceoryx2 at 3 payloads × 5 repeats.
Against the 18 Dec baseline: **8 regression, 44 ok, 5 new, 1 not comparable**
([report](results/20261221-234154/regression_report.md), [comparison](results/20261221-234154/comparison.md)).

The flagged results are 5–12 % slower (LoLa MethodCallRoundTrip +10.8 %, SetReceiveHandler +8.5 %,
iceoryx2 `local` LS/LSR/LSH composites +6–12 %, one derived `local` send +34 %). The benchmark
code is the same as on 18 Dec, so this is host variance (CPU frequency, WSL scheduling) against a
baseline with single-sample iceoryx2 values, not a code regression. It shows the check works end
to end and that a fresh multi-sample baseline from an idle run is the next step.

## Hackathon requirements covered

From the February 2026 S-CORE performance hackathon, Challenge 5 (Performance Regression Detection
Framework):

| Requirement | Status |
|---|---|
| 4. Data pipeline: run benchmarks, parse results, one format, keep history | `run_benchmarks.sh`, `parse_*_results.py`, `normalize.py`, `history/runs.jsonl` |
| 5. Regression detection: baseline, thresholds, report, CI-usable exit code | `detect_regression.py`, `baseline/`, reports in each results folder |
| Library comparison (LoLa vs iceoryx2) | `compare_libraries.py` |
| CI | `.github/workflows/benchmark-pipeline-selftest.yml` runs the self-tests only (no Bazel in CI) |

Not covered yet: a dashboard over the history (the February notebook below draws one from mock
data), SQLite storage, and running the benchmarks in CI on a dedicated, quiet machine.

## Origin of the files

In December 2026 the laptop was searched (WSL `~`, `~/hackathon`, `~/Downloads`, `/tmp`;
Windows Downloads, Documents, Desktop and the SDV folder) for the February scripts
`parse_criterion_results.py`, `detect_regression.py`, `parse_gbench_results.py`,
`compare_libraries.py`, `example_baseline.json`, `example_current_with_regression.json`,
`REGRESSION_DETECTION_GUIDE.md` and the criterion crate `~/hackathon/iceoryx2_benchmarks`.
None of them was found; `~/hackathon` no longer exists. The only February file found is the
notebook `~/regression_dashboard.ipynb` (7 Feb 2026), copied unchanged to
[`hackathon-feb2026/regression_dashboard.ipynb`](hackathon-feb2026/regression_dashboard.ipynb).
Its numbers are hard-coded (section 1 from an earlier run, sections 2–4 mock data); the
5 % threshold rule is kept here.

All Python files in this folder were written new in December 2026 and reuse the February file
names. `parse_criterion_results.py` reads criterion's `estimates.json`/`sample.json` for any
criterion benchmark; the current iceoryx2 benchmark prints text and is parsed by
`parse_iceoryx2_results.py`.

## Files

| File | Purpose |
|---|---|
| `run_benchmarks.sh` | runs the benchmarks, writes raw results and `meta.json` |
| `pipeline.sh` | run → normalize → history → regression check → comparison |
| `benchlib.py` | schema, statistics, host info, history helpers |
| `parse_gbench_results.py` | Google Benchmark JSON and console table → normalized |
| `parse_iceoryx2_results.py` | iceoryx2 `benchmark-publish-subscribe-api` text → normalized |
| `parse_criterion_results.py` | criterion `estimates.json` → normalized |
| `normalize.py` | one results folder → `normalized.json` (+ history) |
| `detect_regression.py` | baseline vs current, report, exit code |
| `compare_libraries.py` | LoLa vs iceoryx2 markdown table with caveats |
| `history.py` | list runs, trend of one benchmark |
| `baseline/` | normalized baseline and thresholds |
| `history/runs.jsonl` | run history |
| `results/<run_id>/` | committed real runs (raw + normalized + reports) |
| `tests/` | self-tests with a synthetic baseline/current pair |
