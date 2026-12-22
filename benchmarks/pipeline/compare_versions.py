#!/usr/bin/env python3
"""Compare two versions (A = reference, B = candidate) from interleaved run pairs.

Run the two versions alternately (A, B, A, B, ...) on the same idle machine so that power or
CPU-frequency drift hits both alike, normalize every run, then pass the pairs here:

    compare_versions.py --pair A1.json B1.json --pair A2.json B2.json --pair A3.json B3.json \
        [--thresholds baseline/thresholds.json] [--md-out report.md] [--json-out report.json]

Per pair, B is checked against A with the same rule as detect_regression.py (noise band
max(threshold, 2 x cv), rules from the thresholds file). Per benchmark the report gives the median
of the pair changes, their min..max, and the verdict:

    slower in all pairs / faster in all pairs   every pair is outside the noise band, same direction
    mixed                                       some pairs outside the band, not all the same way
    same                                        no pair outside the band
"""
import argparse
import statistics
import sys

from benchlib import load_json, now_iso, save_json
from detect_regression import compare_runs


def compare_pairs(pairs, threshold=0.05, cv_factor=2.0, min_abs_ns=1.0, metric="median", rules=None):
    per_id = {}
    for a, b in pairs:
        rep = compare_runs(a, b, threshold, cv_factor, min_abs_ns, metric, rules)
        for r in rep["rows"]:
            per_id.setdefault(r["id"], []).append(r)
    rows = []
    for rid, rs in sorted(per_id.items()):
        changes = [r["change"] for r in rs if r["change"] is not None]
        statuses = [r["status"] for r in rs]
        if len(changes) < len(pairs):
            verdict = "incomplete"
        elif all(s == "regression" for s in statuses):
            verdict = "slower in all pairs"
        elif all(s == "improved" for s in statuses):
            verdict = "faster in all pairs"
        elif any(s in ("regression", "improved") for s in statuses):
            verdict = "mixed"
        else:
            verdict = "same"
        rows.append({
            "id": rid, "library": rs[0]["library"],
            "a_median": statistics.median(r["baseline"] for r in rs if r["baseline"] is not None) if rs[0]["baseline"] is not None else None,
            "b_median": statistics.median(r["current"] for r in rs if r["current"] is not None) if changes else None,
            "change_median": statistics.median(changes) if changes else None,
            "change_min": min(changes) if changes else None,
            "change_max": max(changes) if changes else None,
            "statuses": statuses, "verdict": verdict, "note": rs[0].get("note", ""),
        })
    order = {"slower in all pairs": 0, "faster in all pairs": 1, "mixed": 2, "same": 3, "incomplete": 4}
    rows.sort(key=lambda r: (order[r["verdict"]], r["id"]))
    return {"generated": now_iso(), "pairs": [[a.get("run_id"), b.get("run_id")] for a, b in pairs],
            "settings": {"metric": metric, "threshold": threshold, "cv_factor": cv_factor, "min_abs_ns": min_abs_ns},
            "summary": {v: sum(1 for r in rows if r["verdict"] == v) for v in order}, "rows": rows}


def _pct(v):
    return "-" if v is None else f"{v * 100:+.1f} %"


def to_markdown(rep, a_name="A", b_name="B"):
    s = rep["summary"]
    lines = [f"# {b_name} vs {a_name}: {len(rep['pairs'])} interleaved pairs", "",
             "Pairs: " + "; ".join(f"`{a}` / `{b}`" for a, b in rep["pairs"]), "",
             f"Metric: median ns. A difference counts in a pair when it is outside max("
             f"{rep['settings']['threshold'] * 100:.0f} %, {rep['settings']['cv_factor']:g} x cv) or the per-benchmark "
             "rule in thresholds.json.", "",
             "**" + ", ".join(f"{s[k]} {k}" for k in s if s[k]) + "**", "",
             f"| Verdict | Benchmark | {a_name} ns | {b_name} ns | Change (median) | Range over pairs | Note |",
             "|---|---|---:|---:|---:|---|---|"]
    for r in rep["rows"]:
        a = "-" if r["a_median"] is None else f"{r['a_median']:,.1f}"
        b = "-" if r["b_median"] is None else f"{r['b_median']:,.1f}"
        rng = "-" if r["change_min"] is None else f"{_pct(r['change_min'])} .. {_pct(r['change_max'])}"
        lines.append(f"| {r['verdict']} | `{r['id']}` | {a} | {b} | {_pct(r['change_median'])} | {rng} | {r['note']} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pair", nargs=2, action="append", required=True, metavar=("A.json", "B.json"))
    ap.add_argument("--a-name", default="A")
    ap.add_argument("--b-name", default="B")
    ap.add_argument("--thresholds")
    ap.add_argument("--metric", choices=["median", "mean"], default="median")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    cfg = load_json(args.thresholds) if args.thresholds else {}
    rep = compare_pairs([(load_json(a), load_json(b)) for a, b in args.pair],
                        cfg.get("default", 0.05), cfg.get("cv_factor", 2.0), cfg.get("min_abs_ns", 1.0),
                        args.metric, cfg.get("rules"))
    md = to_markdown(rep, args.a_name, args.b_name)
    print(md)
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as f:
            f.write(md)
    if args.json_out:
        save_json(rep, args.json_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
