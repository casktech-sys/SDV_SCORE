#!/usr/bin/env python3
"""Read the run history (history/runs.jsonl, one normalized run per line, appended by normalize.py).

Usage:
  history.py list                     runs in the history
  history.py trend PATTERN            median of every result whose id contains PATTERN, per run
  history.py --history FILE ...       use another history file
"""
import argparse
import os
import sys

from benchlib import read_history

DEFAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "history", "runs.jsonl")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--history", default=DEFAULT)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    t = sub.add_parser("trend")
    t.add_argument("pattern")
    args = ap.parse_args(argv)
    runs = read_history(args.history)
    if args.cmd == "list":
        for r in runs:
            print(f"{r['run_id']:<20} {r['timestamp']:<26} {len(r['results']):>4} results")
        return 0
    ids = sorted({x["id"] for r in runs for x in r["results"] if args.pattern in x["id"]})
    for rid in ids:
        print(rid)
        for r in runs:
            for x in r["results"]:
                if x["id"] == rid:
                    v = x.get("median") if x.get("median") is not None else x.get("mean")
                    print(f"  {r['run_id']:<20} {v:>12,.1f} ns")
    return 0


if __name__ == "__main__":
    sys.exit(main())
