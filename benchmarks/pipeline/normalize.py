#!/usr/bin/env python3
"""Normalize one results folder (written by run_benchmarks.sh, or an older log folder such as
../lola-iceoryx2/results-20261218) into ONE normalized run JSON, and optionally append it to the
history.

What is picked up in RESULTS_DIR:
  lola_*.json            Google Benchmark JSON (--benchmark_out)          -> library "lola"
  lola_*_run.log/.log    Google Benchmark console table, only when there is no JSON for that binary
  iox2_api_p*.log        iceoryx2 benchmark-publish-subscribe-api output  -> library "iceoryx2"
  meta.json              run metadata written by run_benchmarks.sh (timestamp, git revisions, core)
  --criterion DIR        optional criterion results folder

Usage:
  normalize.py RESULTS_DIR [--out RESULTS_DIR/normalized.json] [--history history/runs.jsonl]
               [--run-id ID] [--timestamp ISO] [--criterion DIR --criterion-library NAME]
"""
import argparse
import json
import re
import sys
from pathlib import Path

from benchlib import append_history, host_info, load_json, make_run, save_json
from parse_criterion_results import parse_criterion_dir
from parse_gbench_results import gbench_console_to_json, parse_gbench_json
from parse_iceoryx2_results import parse_logs

_ISO = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
_LOAD = re.compile(r"^Load Average: ([\d.]+), ([\d.]+), ([\d.]+)")
_SKIP_JSON = {"normalized.json", "meta.json"}


def _log_stem(path):
    stem = path.stem
    return stem[:-4] if stem.endswith("_run") else stem


def normalize_dir(results_dir, run_id=None, timestamp=None, criterion=None, criterion_library="iceoryx2"):
    d = Path(results_dir)
    results, sources, load_avg = [], [], {}
    stamps = []
    json_bins = set()

    for f in sorted(d.glob("*.json")):
        if f.name in _SKIP_JSON or f.name.startswith(("regression_report", "comparison")):
            continue
        try:
            data = load_json(f)
        except ValueError:
            continue
        if isinstance(data, dict) and "benchmarks" in data and "context" in data:
            results += parse_gbench_json(data, "lola")
            sources.append(f.name)
            json_bins.add(f.stem)
            ctx = data["context"]
            if ctx.get("load_avg"):
                load_avg[f.stem] = ctx["load_avg"]
            if ctx.get("date"):
                stamps.append(ctx["date"])

    for f in sorted(d.glob("lola_*.log")):
        stem = _log_stem(f)
        if stem in json_bins or stem.endswith(("_build", "_check")):
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        data = gbench_console_to_json(text)
        if not data["benchmarks"]:
            continue
        results += parse_gbench_json(data, "lola")
        sources.append(f.name)
        for line in text.splitlines():
            line = line.strip()
            if _ISO.match(line):
                stamps.append(line)
            m = _LOAD.match(line)
            if m:
                load_avg[stem] = [float(x) for x in m.groups()]

    iox = sorted(d.glob("iox2_api_p*.log"))
    if iox:
        results += parse_logs([f.read_text(encoding="utf-8", errors="replace") for f in iox])
        sources += [f.name for f in iox]

    if criterion:
        results += parse_criterion_dir(criterion, criterion_library)
        sources.append(str(criterion))

    meta = load_json(d / "meta.json") if (d / "meta.json").exists() else {}
    if load_avg:
        meta["load_avg_at_start"] = load_avg
    ids = [r["id"] for r in results]
    dups = sorted({i for i in ids if ids.count(i) > 1})
    if dups:
        print(f"warning: duplicate result ids: {dups}", file=sys.stderr)
    # Host info describes the machine the benchmarks ran on: for a board or qemu run it comes from
    # meta.json (collected on the target); for a local run it is this machine.
    target_host = meta.pop("host", {}) or {}
    kind = (meta.get("target") or {}).get("kind", "local")
    if kind == "local":
        host = host_info()
        host.update(target_host)
    else:
        host = target_host
    return make_run(results,
                    run_id=run_id or meta.pop("run_id", None) or d.name,
                    timestamp=timestamp or meta.pop("timestamp", None) or (min(stamps) if stamps else None),
                    host=host, meta=meta, sources=sources)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results_dir")
    ap.add_argument("--out", help="default: RESULTS_DIR/normalized.json")
    ap.add_argument("--history", help="append the run to this JSON Lines file")
    ap.add_argument("--run-id")
    ap.add_argument("--timestamp")
    ap.add_argument("--criterion")
    ap.add_argument("--criterion-library", default="iceoryx2")
    args = ap.parse_args(argv)
    run = normalize_dir(args.results_dir, args.run_id, args.timestamp, args.criterion, args.criterion_library)
    if not run["results"]:
        print(f"error: no benchmark results found in {args.results_dir}", file=sys.stderr)
        return 2
    out = args.out or str(Path(args.results_dir) / "normalized.json")
    save_json(run, out)
    if args.history:
        append_history(run, args.history)
    print(f"normalized {len(run['results'])} results from {len(run['sources'])} files -> {out}"
          + (f" (appended to {args.history})" if args.history else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
