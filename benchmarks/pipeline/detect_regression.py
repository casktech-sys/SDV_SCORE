#!/usr/bin/env python3
"""Compare a normalized benchmark run against a baseline and flag regressions.

For every benchmark in the baseline (matched by result id):
    change     = (current - baseline) / baseline          on the chosen metric (default: median)
    noise_band = max(threshold, cv_factor * cv)
                 cv is the baseline cv when the baseline has more than one sample,
                 otherwise the current run's cv (a single sample has no spread)
    REGRESSION   change >  +noise_band  (slower)
    IMPROVED     change <  -noise_band  (faster)
    ok           otherwise, or when |current - baseline| < min_abs_ns
Benchmarks missing from the current run are reported as "missing"; new ones as "new".

Defaults: threshold 5 %, cv_factor 2, min_abs_ns 1 ns. A thresholds file can override them and
set per-benchmark rules (fnmatch patterns on the result id, first match wins):

    {"default": 0.05, "cv_factor": 2.0, "min_abs_ns": 1.0,
     "rules": [{"match": "iceoryx2/*/api/*", "threshold": 0.20, "note": "derived by subtraction"},
               {"match": "lola/*SetAndUnset*", "ignore": true}]}

Baseline and run must come from the same target (meta.target.name, written by run_benchmarks.sh):
comparing a board run with a laptop baseline is refused with exit status 2 unless
--allow-cross-target is given. Runs without a target name (older runs) are accepted with a warning.

Exit status: 1 if any regression (or any missing benchmark with --fail-on-missing), 2 on a
target mismatch, else 0.

Usage:
  detect_regression.py BASELINE.json CURRENT.json [--thresholds FILE] [--threshold 0.05]
      [--cv-factor 2] [--min-abs-ns 1] [--metric median|mean]
      [--json-out report.json] [--md-out report.md] [--fail-on-missing] [--allow-cross-target]
"""
import argparse
import fnmatch
import sys

from benchlib import load_json, now_iso, save_json

STATUS_ORDER = {"regression": 0, "missing": 1, "improved": 2, "ok": 3, "new": 4, "ignored": 5, "not_comparable": 6}


def target_name(run):
    return ((run.get("meta") or {}).get("target") or {}).get("name")


def _value(r, metric):
    v = r.get(metric)
    return v if v is not None else r.get("mean")


def _rule(rid, rules):
    for rule in rules or []:
        if fnmatch.fnmatchcase(rid, rule["match"]):
            return rule
    return {}


def compare_runs(baseline, current, threshold=0.05, cv_factor=2.0, min_abs_ns=1.0, metric="median", rules=None):
    base = {r["id"]: r for r in baseline["results"]}
    cur = {r["id"]: r for r in current["results"]}
    rows = []
    for rid in sorted(base):
        b = base[rid]
        rule = _rule(rid, rules)
        row = {"id": rid, "library": b["library"], "benchmark": b["benchmark"], "params": b.get("params", {}),
               "metric": metric, "baseline": _value(b, metric), "current": None, "change": None,
               "threshold": rule.get("threshold", threshold), "noise_band": None, "status": None,
               "note": rule.get("note", "")}
        rows.append(row)
        if rule.get("ignore"):
            row["status"] = "ignored"
            continue
        c = cur.get(rid)
        if c is None:
            row["status"] = "missing"
            continue
        bv, cv_ = _value(b, metric), _value(c, metric)
        row["current"] = cv_
        if bv is None or cv_ is None or bv <= 0:
            row["status"] = "not_comparable"
            continue
        change = (cv_ - bv) / bv
        spread = b.get("cv") if (b.get("samples") or 0) > 1 else c.get("cv")
        band = max(row["threshold"], cv_factor * (spread or 0.0))
        row["change"] = round(change, 5)
        row["noise_band"] = round(band, 5)
        if abs(cv_ - bv) < min_abs_ns:
            row["status"] = "ok"
            row["note"] = (row["note"] + "; " if row["note"] else "") + f"below {min_abs_ns} ns absolute"
        elif change > band:
            row["status"] = "regression"
        elif change < -band:
            row["status"] = "improved"
        else:
            row["status"] = "ok"
    for rid in sorted(set(cur) - set(base)):
        c = cur[rid]
        rows.append({"id": rid, "library": c["library"], "benchmark": c["benchmark"], "params": c.get("params", {}),
                     "metric": metric, "baseline": None, "current": _value(c, metric), "change": None,
                     "threshold": None, "noise_band": None, "status": "new", "note": ""})
    rows.sort(key=lambda r: (STATUS_ORDER[r["status"]], r["id"]))
    summary = {s: sum(1 for r in rows if r["status"] == s) for s in STATUS_ORDER}
    return {
        "generated": now_iso(),
        "baseline_target": target_name(baseline), "current_target": target_name(current),
        "baseline_run": baseline.get("run_id"), "baseline_timestamp": baseline.get("timestamp"),
        "current_run": current.get("run_id"), "current_timestamp": current.get("timestamp"),
        "settings": {"metric": metric, "threshold": threshold, "cv_factor": cv_factor, "min_abs_ns": min_abs_ns},
        "summary": summary,
        "rows": rows,
    }


def _fmt(v, digits=1):
    return "-" if v is None else f"{v:,.{digits}f}"


def _pct(v):
    return "-" if v is None else f"{v * 100:+.1f} %"


def to_markdown(report):
    s = report["summary"]
    lines = [
        f"# Regression report: {report['current_run']} vs baseline {report['baseline_run']}",
        "",
        f"Target: {report.get('current_target') or 'unknown'} (baseline: {report.get('baseline_target') or 'unknown'}).",
        "",
        f"Metric: {report['settings']['metric']} (ns). Default threshold {report['settings']['threshold'] * 100:.0f} %, "
        f"noise band = max(threshold, {report['settings']['cv_factor']:g} x cv), "
        f"changes under {report['settings']['min_abs_ns']:g} ns are ignored.",
        "",
        "**" + ", ".join(f"{s[k]} {k}" for k in STATUS_ORDER if s[k]) + "**",
        "",
        "| Status | Benchmark | Baseline ns | Current ns | Change | Band | Note |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    label = {"regression": "REGRESSION", "improved": "improved", "ok": "ok", "missing": "missing",
             "new": "new", "ignored": "ignored", "not_comparable": "n/a"}
    for r in report["rows"]:
        band = "-" if r["noise_band"] is None else f"±{r['noise_band'] * 100:.1f} %"
        lines.append(f"| {label[r['status']]} | `{r['id']}` | {_fmt(r['baseline'])} | {_fmt(r['current'])} | "
                     f"{_pct(r['change'])} | {band} | {r['note']} |")
    return "\n".join(lines) + "\n"


def to_text(report):
    s = report["summary"]
    out = [f"Regression check: {report['current_run']} vs baseline {report['baseline_run']} "
           f"(metric {report['settings']['metric']})",
           "  " + ", ".join(f"{s[k]} {k}" for k in STATUS_ORDER if s[k])]
    w = max([len(r["id"]) for r in report["rows"]] + [10])
    for r in report["rows"]:
        out.append(f"  {r['status'].upper():<14} {r['id']:<{w}} {_fmt(r['baseline']):>10} -> {_fmt(r['current']):>10}"
                   f"  {_pct(r['change']):>9}" + (f"  (band ±{r['noise_band'] * 100:.1f} %)" if r["noise_band"] else ""))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("baseline")
    ap.add_argument("current")
    ap.add_argument("--thresholds", help="JSON file with default, cv_factor, min_abs_ns and rules")
    ap.add_argument("--threshold", type=float)
    ap.add_argument("--cv-factor", type=float)
    ap.add_argument("--min-abs-ns", type=float)
    ap.add_argument("--metric", choices=["median", "mean"], default="median")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--fail-on-missing", action="store_true")
    ap.add_argument("--allow-cross-target", action="store_true")
    args = ap.parse_args(argv)

    cfg = load_json(args.thresholds) if args.thresholds else {}
    baseline, current = load_json(args.baseline), load_json(args.current)
    bt, ct = target_name(baseline), target_name(current)
    if bt and ct and bt != ct and not args.allow_cross_target:
        print(f"error: baseline is from target '{bt}', this run from '{ct}'. Use the baseline of the same "
              f"target (baseline/{ct}/baseline.json) or pass --allow-cross-target.", file=sys.stderr)
        return 2
    if not (bt and ct):
        print(f"warning: target unknown (baseline: {bt}, run: {ct}); make sure both come from the same machine",
              file=sys.stderr)
    report = compare_runs(
        baseline, current,
        threshold=args.threshold if args.threshold is not None else cfg.get("default", 0.05),
        cv_factor=args.cv_factor if args.cv_factor is not None else cfg.get("cv_factor", 2.0),
        min_abs_ns=args.min_abs_ns if args.min_abs_ns is not None else cfg.get("min_abs_ns", 1.0),
        metric=args.metric, rules=cfg.get("rules"))
    print(to_text(report))
    if args.json_out:
        save_json(report, args.json_out)
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as f:
            f.write(to_markdown(report))
    failed = report["summary"]["regression"] > 0 or (args.fail_on_missing and report["summary"]["missing"] > 0)
    print("RESULT: " + ("REGRESSION DETECTED" if failed else "no regression"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
