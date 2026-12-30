#!/usr/bin/env python3
"""Decide whether a candidate may pass, from the rounds written by ab_run.sh.

    gate.py RESULTS_DIR [--config config.toml]      writes gate.json and gate.md into RESULTS_DIR

A benchmark counts as slower only if it is outside its noise band in EVERY round
(compare_versions.py). Before that, the control (the reference measured twice) is checked the same
way: a benchmark that moved there as well cannot be judged on this machine.

    regression     slower in every round by at least min_change (config.toml), and the control was quiet  -> fails the gate
    accepted       a regression listed in config.toml, still within max_change
    undecided      the control moved too                                     -> fails nothing, is reported
    improved, ok

Exit status: 0 pass, 1 regression or a benchmark went missing, 3 the machine is too noisy to say that
nothing got slower: more than 10 % of the benchmarks undecided, or the control typically moved by more
than 10 % in its worst round.
"""
import argparse
import fnmatch
import statistics
import sys
from pathlib import Path

import config
from benchlib import load_json, now_iso, save_json
from compare_versions import compare_pairs

MOVED = ("slower in all pairs", "faster in all pairs")
ORDER = ["regression", "missing", "undecided", "accepted", "improved", "ok"]
MAX_UNDECIDED = 0.10
MAX_NOISE = 0.10       # on GitHub runners the control stays within 1 %


def accepted_entry(rid, version, change, entries):
    for e in entries:
        if fnmatch.fnmatchcase(rid, e["match"]) and e.get("candidate", version) == version and change <= e["max_change"]:
            return e
    return None


def decide(reference, control, candidate, thresholds, accepted=(), candidate_version=None, min_change=0.0):
    """Each of the first three is a list of normalized runs, one per round, in the same order."""
    def pairs(other):
        return compare_pairs(list(zip(reference, other)), thresholds.get("default", 0.05),
                             thresholds.get("cv_factor", 2.0), thresholds.get("min_abs_ns", 1.0), "median",
                             thresholds.get("rules"))["rows"]
    ctrl = {r["id"]: r for r in pairs(control)}
    measured = {r["library"] for run in candidate for r in run["results"]}
    rows = []
    for r in pairs(candidate):
        c = ctrl.get(r["id"])
        if r["library"] not in measured or c is None:
            continue  # library not part of the candidate, or a benchmark the reference does not have
        row = {k: r[k] for k in ("id", "library", "change_median", "change_min", "change_max", "note")}
        row |= {"reference_ns": r["a_median"], "candidate_ns": r["b_median"],
                "control_change": c["change_median"], "control_min": c["change_min"],
                "control_max": c["change_max"], "control_verdict": c["verdict"], "reason": ""}
        if r["verdict"] == "incomplete":
            gone = "missing" in r["statuses"]
            row["status"] = "missing" if gone else "ok"
            row["reason"] = "" if gone else "too close to zero to compare"
        elif r["verdict"] in MOVED and c["verdict"] in MOVED:
            row["status"] = "undecided"
            row["reason"] = "the reference differs from itself on this machine"
        elif r["verdict"] == "slower in all pairs":
            e = accepted_entry(r["id"], candidate_version, r["change_max"], accepted)
            row["status"] = "accepted" if e else "regression" if r["change_median"] >= min_change else "ok"
            if e:
                row["reason"], row["evidence"] = e["reason"], e.get("evidence", "")
        elif r["verdict"] == "faster in all pairs":
            row["status"] = "improved"
        else:
            row["status"] = "ok"
        rows.append(row)
    rows.sort(key=lambda r: (ORDER.index(r["status"]), r["id"]))
    summary = {s: sum(r["status"] == s for r in rows) for s in ORDER}
    false_alarms = sorted(r["id"] for r in ctrl.values() if r["verdict"] in MOVED)
    # differences of two loops scatter more, so only directly measured benchmarks count
    worst = [max(abs(r["control_min"]), abs(r["control_max"])) for r in rows
             if r["control_min"] is not None and "derived" not in (r["note"] or "")]
    noise = statistics.median(worst) if worst else 0.0
    if not rows:
        raise ValueError("no benchmark was measured in both the reference and the candidate")
    if summary["regression"] or summary["missing"]:
        verdict = "fail"
    elif summary["undecided"] > MAX_UNDECIDED * len(rows) or noise > MAX_NOISE:
        verdict = "undecided"
    else:
        verdict = "pass"
    return {"generated": now_iso(), "verdict": verdict, "summary": summary,
            "control": {"benchmarks": len(ctrl), "false_alarms": false_alarms, "noise": noise}, "rows": rows}


def to_markdown(g):
    pct = lambda v: "-" if v is None else f"{v * 100:+.1f} %"
    ns = lambda v: "-" if v is None else f"{v:,.1f}"
    s = g["summary"]
    out = [f"# {g['candidate']['name']} against {g['reference']['name']}: {g['verdict']}", "",
           f"Target {g['target']}, {g['rounds']} rounds. " + ", ".join(f"{s[k]} {k}" for k in ORDER if s[k]) + ".",
           f"Control (reference measured twice): {len(g['control']['false_alarms'])} false alarms in "
           f"{g['control']['benchmarks']} benchmarks, typical worst round {g['control']['noise'] * 100:.1f} % off.", "",
           "| Status | Benchmark | Reference ns | Candidate ns | Change | Range over rounds | Control | Reason |",
           "|---|---|---:|---:|---:|---|---:|---|"]
    for r in g["rows"]:
        out.append(f"| {r['status']} | `{r['id']}` | {ns(r['reference_ns'])} | {ns(r['candidate_ns'])} | "
                   f"{pct(r['change_median'])} | {pct(r['change_min'])} .. {pct(r['change_max'])} | "
                   f"{pct(r['control_change'])} | {r['reason'] or r['note']} |")
    if g["control"]["false_alarms"]:
        out += ["", "Moved in the control: " + ", ".join(f"`{i}`" for i in g["control"]["false_alarms"])]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results_dir")
    ap.add_argument("--config")
    args = ap.parse_args(argv)
    cfg, d = config.load(args.config), Path(args.results_dir)
    rounds = sorted(d.glob("r[0-9]*"), key=lambda p: int(p.name[1:]))
    runs = {v: [load_json(r / v / "normalized.json") for r in rounds] for v in ("reference", "control", "candidate")}
    if not rounds:
        print(f"no rounds in {d}", file=sys.stderr)
        return 2
    g = decide(runs["reference"], runs["control"], runs["candidate"],
               load_json(config.HERE / cfg["gate"]["thresholds"]), cfg["gate"].get("accepted", []),
               cfg["candidate"]["communication"], cfg["gate"].get("min_change", 0.0))
    first = runs["reference"][0]
    g |= {"run_id": d.resolve().name, "timestamp": first["timestamp"], "rounds": len(rounds),
          "target": (first["meta"].get("target") or {}).get("name"), "host": first["host"],
          "reference": cfg["reference"], "candidate": cfg["candidate"]}
    save_json(g, d / "gate.json")
    (d / "gate.md").write_text(to_markdown(g), encoding="utf-8")
    print(to_markdown(g))
    return {"pass": 0, "fail": 1, "undecided": 3}[g["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
