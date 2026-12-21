#!/usr/bin/env python3
"""Turn Rust criterion results (target/criterion/<group>/<bench>/new/estimates.json and sample.json)
into normalized results.

The February 2026 hackathon plan had a parse_criterion_results.py for a criterion crate in
~/hackathon/iceoryx2_benchmarks; neither was found on this machine in Dec 2026, so this is a
small replacement. The current iceoryx2 API benchmark prints text and is handled by
parse_iceoryx2_results.py; this parser is for any criterion-based Rust benchmark.

Usage:  parse_criterion_results.py target/criterion --library iceoryx2 [--out normalized.json]
"""
import argparse
import json
import sys
from pathlib import Path

from benchlib import load_json, make_result, make_run, save_json


def parse_criterion_dir(root, library):
    root = Path(root)
    results = []
    for est_path in sorted(root.rglob("new/estimates.json")):
        bench_dir = est_path.parent.parent
        bench = bench_dir.relative_to(root).as_posix()
        est = load_json(est_path)
        per_iter = None
        sample_path = est_path.parent / "sample.json"
        if sample_path.exists():
            s = load_json(sample_path)
            per_iter = [t / i for t, i in zip(s.get("times", []), s.get("iters", [])) if i]
        results.append(make_result(
            library, bench, {}, samples=per_iter or None,
            mean=est["mean"]["point_estimate"],
            median=est["median"]["point_estimate"],
            stddev=est["std_dev"]["point_estimate"],
        ))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("criterion_dir")
    ap.add_argument("--library", default="iceoryx2")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    run = make_run(parse_criterion_dir(args.criterion_dir, args.library), sources=[args.criterion_dir])
    if args.out:
        save_json(run, args.out)
    else:
        json.dump(run, sys.stdout, indent=2)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
