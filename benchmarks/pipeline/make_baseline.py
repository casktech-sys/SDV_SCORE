#!/usr/bin/env python3
"""Merge several normalized runs of the SAME target into one baseline.

Per result id the per-repetition values of all runs are pooled (LoLa: 10 repetitions per run,
iceoryx2: IOX_REPEATS per run), and mean/median/stddev/cv/min/max are recomputed from the pool.
Results that only have aggregates (old console logs) are averaged: mean and median are the mean
of the runs' values, stddev the largest one.

Usage:  make_baseline.py RUN.json [RUN.json ...] --out baseline/<target>/baseline.json [--run-id ID]
"""
import argparse
import statistics
import sys

from benchlib import load_json, make_result, make_run, now_iso, save_json


def _target(run):
    return ((run.get("meta") or {}).get("target") or {}).get("name")


def merge_runs(runs, run_id=None):
    targets = {_target(r) for r in runs}
    if len(targets) > 1:
        raise ValueError(f"runs come from different targets: {sorted(map(str, targets))}")
    pooled, agg, order, first = {}, {}, [], {}
    for run in runs:
        for r in run["results"]:
            rid = r["id"]
            if rid not in first:
                first[rid] = r
                order.append(rid)
            if r.get("values"):
                pooled.setdefault(rid, []).extend(r["values"])
            else:
                agg.setdefault(rid, []).append(r)
    results = []
    for rid in order:
        f = first[rid]
        if rid in pooled:
            results.append(make_result(f["library"], f["benchmark"], f["params"], samples=pooled[rid]))
        else:
            rs = agg[rid]
            mean = statistics.fmean(x["mean"] for x in rs)
            median = statistics.fmean(x["median"] if x.get("median") is not None else x["mean"] for x in rs)
            stddev = max((x.get("stddev") or 0.0) for x in rs)
            results.append(make_result(f["library"], f["benchmark"], f["params"], mean=mean, median=median,
                                       stddev=stddev, n=sum(x.get("samples") or 0 for x in rs) or None))
    base = runs[0]
    meta = dict(base.get("meta") or {})
    meta["merged_from"] = [r.get("run_id") for r in runs]
    meta["load_avg_before"] = [(r.get("meta") or {}).get("load_avg_before") for r in runs]
    return make_run(results, run_id=run_id or f"baseline-{base.get('run_id')}", timestamp=now_iso(),
                    host=base.get("host"), meta=meta, sources=[s for r in runs for s in r.get("sources", [])])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--run-id")
    args = ap.parse_args(argv)
    try:
        merged = merge_runs([load_json(p) for p in args.runs], args.run_id)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    save_json(merged, args.out)
    print(f"baseline of {len(merged['results'])} results from {len(args.runs)} runs -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
