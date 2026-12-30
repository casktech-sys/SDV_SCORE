#!/usr/bin/env python3
"""Turn Google Benchmark output (the LoLa api_microbenchmarks) into normalized results.

Two inputs are supported:
  * the JSON file written with --benchmark_out=<file> --benchmark_out_format=json (preferred), and
  * the console table (used for the 18 Dec 2026 logs, which were recorded before JSON output existed).

The real (wall clock) time is used: all LoLa benchmarks call UseRealTime() or UseManualTime().
User counters whose name ends in "_ns" (for example one_way_delivery_ns) become their own
result "<benchmark>/<counter>".

Usage:  parse_gbench_results.py FILE [FILE ...] [--library lola] [--out normalized.json]
"""
import argparse
import json
import re
import sys

from benchlib import UNIT_TO_NS, make_result, make_run, save_json

_DROP = re.compile(r"^(repeats|threads|min_time|min_warmup_time|iterations):|^(process_time|real_time|manual_time)$")
_KNOWN = {
    "name", "family_index", "per_family_instance_index", "run_name", "run_type", "repetitions",
    "repetition_index", "threads", "iterations", "real_time", "cpu_time", "time_unit",
    "aggregate_name", "aggregate_unit", "error_occurred", "error_message", "label",
    "items_per_second", "bytes_per_second",
}


def _num(v):
    try:
        return int(v)
    except ValueError:
        try:
            return float(v)
        except ValueError:
            return v


def split_name(run_name):
    """'Fixture/Name/64/repeats:10/real_time/threads:1' -> ('Fixture/Name', {'arg0': 64})."""
    keep, params, nargs = [], {}, 0
    for part in run_name.split("/"):
        if _DROP.match(part):
            continue
        if ":" in part:
            k, v = part.split(":", 1)
            params[k] = _num(v)
        elif keep and re.fullmatch(r"-?\d+", part):
            params[f"arg{nargs}"] = int(part)
            nargs += 1
        else:
            keep.append(part)
    return "/".join(keep), params


def parse_gbench_json(data, library="lola"):
    groups, order = {}, []
    for b in data.get("benchmarks", []):
        if b.get("error_occurred"):
            print(f"warning: {b.get('name')} reported an error: {b.get('error_message')}", file=sys.stderr)
            continue
        run_name = b.get("run_name") or b["name"]
        g = groups.get(run_name)
        if g is None:
            g = groups[run_name] = {"iters": [], "aggs": {}, "c_iters": {}, "c_aggs": {}, "reps": b.get("repetitions")}
            order.append(run_name)
        factor = UNIT_TO_NS[b.get("time_unit", "ns")]
        counters = {k: v for k, v in b.items()
                    if k not in _KNOWN and isinstance(v, (int, float)) and not isinstance(v, bool)}
        if b.get("run_type") == "aggregate":
            agg = b.get("aggregate_name")
            if agg not in ("mean", "median", "stddev", "cv"):
                continue
            pct = agg == "cv" or b.get("aggregate_unit") == "percentage"
            g["aggs"][agg] = b["real_time"] if pct else b["real_time"] * factor
            for k, v in counters.items():
                g["c_aggs"].setdefault(k, {})[agg] = v
        else:
            g["iters"].append(b["real_time"] * factor)
            for k, v in counters.items():
                g["c_iters"].setdefault(k, []).append(v)

    results = []
    for run_name in order:
        g = groups[run_name]
        bench, params = split_name(run_name)
        results.append(_result(library, bench, params, g["iters"], g["aggs"], g["reps"]))
        for cname in sorted(set(g["c_iters"]) | set(g["c_aggs"])):
            if cname.endswith("_ns"):
                results.append(_result(library, f"{bench}/{cname}", params,
                                       g["c_iters"].get(cname, []), g["c_aggs"].get(cname, {}), g["reps"]))
    return results


def _result(library, bench, params, iters, aggs, reps):
    return make_result(library, bench, params, samples=iters or None,
                       mean=aggs.get("mean"), median=aggs.get("median"),
                       stddev=aggs.get("stddev"), cv=aggs.get("cv"),
                       n=len(iters) if iters else reps)


_LINE = re.compile(r"^(?P<name>\S+)\s+(?P<real>[-\d.eE+]+)\s*(?P<ru>ns|us|ms|s|%)\s+"
                   r"(?P<cpu>[-\d.eE+]+)\s*(?P<cu>ns|us|ms|s|%)\s+(?P<iters>\d+)(?P<rest>.*)$")
_AGG = re.compile(r"_(mean|median|stddev|cv)$")
_COUNTER = re.compile(r"(\w+)=([-\d.eE+]+)([kMGTmun%]?)")
_SI = {"": 1.0, "k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "m": 1e-3, "u": 1e-6, "n": 1e-9, "%": 0.01}


def gbench_console_to_json(text):
    """Convert the Google Benchmark console table into the JSON structure parse_gbench_json reads."""
    benchmarks = []
    for line in text.splitlines():
        m = _LINE.match(line.strip())
        if not m:
            continue
        name = m["name"]
        a = _AGG.search(name)
        pct = m["ru"] == "%"
        entry = {
            "name": name,
            "run_name": name[:a.start()] if a else name,
            "run_type": "aggregate" if a else "iteration",
            "time_unit": "ns" if pct else m["ru"],
            "iterations": int(m["iters"]),
            "real_time": float(m["real"]) / (100.0 if pct else 1.0),
        }
        if a:
            entry["aggregate_name"] = a.group(1)
            entry["repetitions"] = int(m["iters"])
            if pct:
                entry["aggregate_unit"] = "percentage"
        for k, v, suffix in _COUNTER.findall(m["rest"]):
            entry[k] = float(v) * _SI[suffix]
        benchmarks.append(entry)
    return {"context": {}, "benchmarks": benchmarks}


def parse_file(path, library="lola"):
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    try:
        data = json.loads(text)
    except ValueError:
        data = gbench_console_to_json(text)
    return parse_gbench_json(data, library)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--library", default="lola")
    ap.add_argument("--out", help="write a normalized run here (default: print to stdout)")
    args = ap.parse_args(argv)
    results = [r for p in args.files for r in parse_file(p, args.library)]
    run = make_run(results, sources=args.files)
    if args.out:
        save_json(run, args.out)
    else:
        json.dump(run, sys.stdout, indent=2)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
