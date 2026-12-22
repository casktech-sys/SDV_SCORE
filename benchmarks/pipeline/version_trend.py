#!/usr/bin/env python3
"""Report how each benchmark developed over several versions.

    version_trend.py --version v0.1.3 r1/a.json r2/a.json r3/a.json \
                     --version v0.2.1 r1/b.json r2/b.json r3/b.json ... [--md-out trend.md]

Give the versions oldest first, each with one normalized run per round, rounds in the same order.
Each version is checked against the one before it, and the last against the first, with the rule of
compare_versions.py: a change counts only when every round is outside the noise band.
"""
import argparse
import sys

from benchlib import load_json
from compare_versions import compare_pairs

SHORT = {"slower in all pairs": "slower", "faster in all pairs": "faster"}


def trend(versions, cfg):
    """versions: [(name, [run, ...])]. Returns {benchmark id: {"steps": [...], "overall": row or None}}."""
    if len({len(runs) for _, runs in versions}) != 1:
        raise ValueError("every version needs the same number of rounds")

    def rows(a, b):
        rep = compare_pairs(list(zip(a, b)), cfg.get("default", 0.05), cfg.get("cv_factor", 2.0),
                            cfg.get("min_abs_ns", 1.0), "median", cfg.get("rules"))
        return {r["id"]: r for r in rep["rows"]}

    out = {}
    for (_, before), (name, after) in zip(versions, versions[1:]):
        for rid, row in rows(before, after).items():
            out.setdefault(rid, {"steps": {}})["steps"][name] = row
    overall = rows(versions[0][1], versions[-1][1])
    for rid, item in out.items():
        item["overall"] = overall.get(rid)
    return out


def _change(row):
    if row is None or row["change_median"] is None:
        return "-", "-"
    return f"{row['change_median'] * 100:+.1f} %", SHORT.get(row["verdict"], row["verdict"])


def to_markdown(versions, result):
    names = [n for n, _ in versions]
    lines = [f"# LoLa from {names[0]} to {names[-1]}", "",
             f"Median ns over {len(versions[0][1])} interleaved rounds. \"slower\" or \"faster\" means every round was "
             "outside the noise band; \"mixed\" means only some were."]
    for rid in sorted(result):
        steps = result[rid]["steps"]
        lines += ["", f"## {rid}", "", "| Version | Median ns | Against the version before | Verdict |", "|---|---:|---:|---|"]
        for i, name in enumerate(names):
            if i == 0:
                row = steps.get(names[1])
                value, change, verdict = (row or {}).get("a_median"), "", ""
            else:
                row = steps.get(name)
                value = (row or {}).get("b_median")
                change, verdict = _change(row)
            lines.append(f"| {name} | {'-' if value is None else f'{value:,.1f}'} | {change} | {verdict} |")
        change, verdict = _change(result[rid]["overall"])
        lines.append(f"\n{names[0]} to {names[-1]}: {change}, {verdict}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", nargs="+", action="append", required=True, metavar=("NAME", "RUN.json"))
    ap.add_argument("--thresholds")
    ap.add_argument("--md-out")
    args = ap.parse_args(argv)
    if len(args.version) < 2:
        ap.error("give at least two versions")
    versions = [(v[0], [load_json(p) for p in v[1:]]) for v in args.version]
    md = to_markdown(versions, trend(versions, load_json(args.thresholds) if args.thresholds else {}))
    print(md)
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as f:
            f.write(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
