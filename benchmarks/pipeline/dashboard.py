#!/usr/bin/env python3
"""Write the results dashboard: one HTML file that works offline, plus a short Markdown report.

    dashboard.py [--db results.db] [--out report] [--no-build] [--private] [--results DIR]

Rebuilds the database (store.py), reads the newest gate run, vehicle scenario and profile of every
target from it, and puts the data into dashboard/template.html. Emulated targets are left out.
--private adds the Qualcomm Device Cloud and QNX results, which must not be published, and writes to report-private/ instead,
with a notice on the page. --results shows only the runs in another folder (library_gate.sh). Both the folder and its database are git-ignored.
Output: report/dashboard.html, report/report.md, report/data.json, report/csv/*.csv
"""
import argparse
import base64
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

import config
import flamegraph
import store
from benchlib import now_iso, save_json
from compare_libraries import PAIRS
from gate import ORDER

HERE = Path(__file__).resolve().parent
TARGETS = {  # order and names on the page; other targets follow under their own name
    "github-x86_64": "x86-64 Linux (GitHub runner)",
    "github-arm64": "Arm64 Linux (GitHub runner)",
    "wsl2-x86_64": "x86-64 laptop (WSL2)",
    "qdc-iq9075": "Qualcomm IQ-9075 (board)",
    "qnx-vm": "QNX 8.0 (virtual machine)",
    "qdc-rb3gen2": "Qualcomm RB3 Gen 2 (board)",
}
SHORT = {"AllocateSend": "Allocate and send", "AllocateOnly": "Allocate", "SendOnly": "Send",
         "GetNumNewSamplesAvailable": "Count new samples",
         "one_way_delivery_ns": "Event delivery, one way", "EventDeliveryLatency": "Event delivery"}
CASES = ["idle", "busy", "slow_sub", "crash_sub", "crash_pub"]
TOPICS = ["camera", "radar", "state", "diag"]
LIKE_FOR_LIKE = {"Allocate / loan", "Send", "Allocate + Send"}


def label(rid):
    """lola/LolaXyzFixture/AllocateOnly -> Allocate;  iceoryx2/ipc/api/loan@payload_bytes=64 -> ipc loan, 64 B"""
    name, _, params = rid.partition("@")
    parts = name.split("/")
    if parts[0] == "iceoryx2":
        size = f", {int(params.split('=')[1]):,} B" if params.startswith("payload_bytes=") else ""
        return f"iceoryx2 {parts[1]} {parts[-1]}{size}"
    if parts[-1] in SHORT:
        return SHORT[parts[-1]]
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", parts[-1]).split()
    return " ".join([words[0]] + [w.lower() for w in words[1:]])


def count(n, noun):
    word = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"][n] if n < 10 else str(n)
    return f"{word} {noun}{'' if n == 1 else 's'}"


def newest(db, table, target):
    """run_id of the newest run in a table. Run ids are dates on a laptop and rising numbers on GitHub."""
    ids = [r[0] for r in db.execute(f"SELECT DISTINCT run_id FROM {table} WHERE target=?", (target,))]
    return max(ids, key=lambda i: (len(i.split("-")[0]), i), default=None)


def gate_of(db, target):
    run = newest(db, "gates", target)
    if not run:
        return None
    g = dict(db.execute("SELECT * FROM gates WHERE target=? AND run_id=?", (target, run)).fetchone())
    rows = [dict(r) for r in db.execute("SELECT * FROM gate_rows WHERE target=? AND run_id=?", (target, run))]
    for r in rows:
        r["label"] = label(r["id"])
        # not flagged, because this benchmark scatters more than others, but the shift was there in every round
        r["watch"] = r["status"] == "ok" and (r["change_min"] or 0) > 0.05 and abs(r["control_change"] or 0) < 0.02
        if r["watch"]:
            r["reason"] = "More than 5 % slower in every round, but not enough to stop a change: a new build alone can do this. Worth watching."
        r.pop("target"), r.pop("run_id")
    rows.sort(key=lambda r: (ORDER.index(r["status"]), not r["watch"], -(r["change_median"] or 0)))
    return g | {"rows": rows, "reference": versions(json.loads(g["reference"])), "candidate": versions(json.loads(g["candidate"]))}


def versions(side):
    return {k: config.short(v) if k in ("communication", "iceoryx2") else v for k, v in side.items()}


def reference_medians(db, target, tag, gate):
    """{(library, benchmark, payload): ns} for the reference version: median over its runs."""
    if gate:
        where, args = "runs.target=? AND run_id IN (SELECT run_id FROM runs WHERE run_id LIKE ?) AND variant IN ('reference','control')", \
            (target, gate["run_id"] + "-r%")
    else:
        where, args = "runs.target=? AND variant IS NULL AND (communication=? OR communication LIKE ?)", (target, tag, tag + "-%")
    values, runs = {}, set()
    for r in db.execute(f"SELECT results.*, runs.run_id FROM results JOIN runs USING(run_key) WHERE {where}", args):
        values.setdefault((r["library"], r["benchmark"], r["payload_bytes"]), []).append(r["median_ns"])
        runs.add(r["run_id"])
    return {k: statistics.median(v) for k, v in values.items()}, len(runs)


def comparison(med):
    out = []
    for api, lola, iox, note in PAIRS:
        a, b = med.get(("lola", lola, None)), med.get(("iceoryx2", f"ipc/{iox}", 5242880))
        if a is not None and b is not None:
            out.append({"api": api, "lola": a, "iceoryx2": b, "note": note, "like": api in LIKE_FOR_LIKE})
    sizes = [{"api": b.split("/")[-1], "values": {str(p): med.get(("iceoryx2", f"ipc/{b}", p)) for p in (64, 4096, 5242880)}}
             for b in ("api/loan", "api/send", "api/receive", "composite/LSR")]
    return out, [s for s in sizes if all(v is not None for v in s["values"].values())]


def scenario_of(db, target):
    run = newest(db, "scenario", target)
    if not run:
        return None
    rows = [dict(r) for r in db.execute("SELECT library, load_case, topic, p50_us, p95_us, p99_us, max_us, expected, lost, "
                                        "not_sent, damaged, rounds, failed_rounds FROM scenario WHERE target=? AND run_id=?", (target, run))]
    rows.sort(key=lambda r: (CASES.index(r["load_case"]), TOPICS.index(r["topic"]), r["library"] != "lola"))
    rec = [dict(r) for r in db.execute("SELECT library, load_case, process, round, ms FROM recovery WHERE target=? AND run_id=?",
                                       (target, run))]
    return {"run_id": run, "rows": rows, "recovery": rec}


def profiles_of(db, target):
    run = newest(db, "profiles", target)
    out = {}
    for name in [r[0] for r in db.execute("SELECT DISTINCT name FROM profiles WHERE target=? AND run_id=? ORDER BY name", (target, run))]:
        stacks = Counter({tuple(s.split(";")): n for s, n in db.execute(
            "SELECT stack, samples FROM profiles WHERE target=? AND run_id=? AND name=?", (target, run, name))})
        total = sum(stacks.values())
        out[name] = {"tree": flamegraph.as_json(flamegraph.tree(stacks), max(1, total // 1000)), "samples": total,
                     "own": {f: n for f, n in flamegraph.self_time(stacks).most_common(40)}}
    return out


def collect(db, cfg):
    def newest_releases(t):
        # the run that covers most releases, the newest of those
        run = db.execute("SELECT run_id FROM releases WHERE target=? GROUP BY run_id ORDER BY count(DISTINCT communication) DESC, run_id DESC",
                         (t,)).fetchone()
        run = run and run[0]
        return [dict(r) | {"label": label(r["id"])} for r in db.execute(
            "SELECT position, communication, score, id, median_ns, step FROM releases WHERE target=? AND run_id=? ORDER BY id, position", (t, run))]

    known = [r[0] for r in db.execute("SELECT DISTINCT target FROM runs WHERE emulated=0 UNION SELECT target FROM scenario "
                                        "UNION SELECT target FROM releases")]
    order = [t for t in TARGETS if t in known] + sorted(set(known) - set(TARGETS))
    targets = []
    for t in order:
        gate = gate_of(db, t)
        med, n = reference_medians(db, t, cfg["reference"]["communication"], gate)
        pairs, sizes = comparison(med)
        cpu = db.execute("SELECT cpu_model, logical_cpus, max(timestamp) FROM runs WHERE target=?", (t,)).fetchone()
        targets.append({"name": t, "label": TARGETS.get(t, t), "cpu": cpu[0], "cores": cpu[1], "date": cpu[2], "gate": gate,
                        "comparison": pairs, "sizes": sizes, "comparison_runs": n, "scenario": scenario_of(db, t),
                        "profiles": profiles_of(db, t), "releases": newest_releases(t)})
    return {"generated": now_iso(), "reference": versions(cfg["reference"]), "candidate": versions(cfg["candidate"]), "targets": targets, "only": cfg.get("only", ""),
            "private": any(t["name"].startswith(store.PRIVATE) for t in targets), "requirements": json.loads((HERE / "dashboard" / "requirements.json").read_text()),
            "runs": db.execute("SELECT count(*) FROM runs").fetchone()[0],
            "results": db.execute("SELECT count(*) FROM results").fetchone()[0]}


def verdict(data):
    """(state, headline, detail) over all targets with a gate run."""
    if data.get("only") == "comparison":
        ref, said = data["reference"], []
        for t in data["targets"]:
            c = next((c for c in t["comparison"] if c["api"] == "Allocate + Send"), None)
            if c:
                said.append(f"{c['lola']:,.0f} ns in LoLa and {c['iceoryx2']:,.0f} ns in iceoryx2 on {t['label'].split(' (')[0]}")
        return "none", f"LoLa {ref['communication']} and iceoryx2 {ref['iceoryx2']} side by side", \
            (f"Publishing one message costs {'; '.join(said)}. " if said else "") + "This page compares; it does not pass or fail anything."
    same = lambda side, other: all(side[k] == other[k] for k in ("communication", "iceoryx2"))
    gates = [(t, t["gate"]) for t in data["targets"] if t["gate"]     # older runs may have compared other versions
             and same(t["gate"]["reference"], data["reference"]) and same(t["gate"]["candidate"], data["candidate"])]
    new, old = data["candidate"], data["reference"]
    changed = [(lib, name) for lib, name in (("communication", "LoLa"), ("iceoryx2", "iceoryx2")) if new[lib] != old[lib]] \
        or [("iceoryx2", "iceoryx2") if data.get("only") == "iceoryx2" else ("communication", "LoLa")]
    cand, ref = (" and ".join(f"{name} {side[lib]}" for lib, name in changed) for side in (new, old))
    is_, pass_ = ("is", "passes") if len(changed) == 1 else ("are", "pass")
    if not gates:
        return "none", "No gate run yet", "Run ab_run.sh to compare a candidate with the reference."
    states = {g["verdict"] for _, g in gates}

    def listed(status):
        found = {}
        for t, g in gates:
            for r in g["rows"]:
                if r["status"] == status:
                    found.setdefault(r["label"], []).append((t, r))
        return found
    short = lambda t: t["label"].split(" (")[0]
    say = lambda found: " ".join(f"{name}: " + ", ".join(
        f"{r['change_median'] * 100:+.0f} % on {short(t)}" if r["change_median"] is not None else f"missing on {short(t)}"
        for t, r in rows) + "." for name, rows in list(found.items())[:4])
    if "fail" in states:
        bad = listed("regression") | listed("missing")
        return "fail", f"{cand}: {count(len(bad), 'benchmark')} slower than {ref}", say(bad)
    if "undecided" in states:
        return "undecided", f"This run cannot judge {cand}", "The reference differed too much from itself. Repeat it on a quieter machine."
    known = listed("accepted")
    watch = [f"{r['label']} on {short(t)} ({r['change_median'] * 100:+.0f} %)" for t, g in gates for r in g["rows"] if r["watch"]]
    watch = f" Worth watching: {', '.join(watch)}." if watch else ""
    if known:
        return "pass", f"{cand} {pass_}, with {count(len(known), 'known slowdown')}", say(known) + watch
    return "pass", f"{cand} {is_} as fast as {ref}", "No benchmark is outside its noise band in every round on any machine." + watch


def markdown(data):
    num = lambda v: "-" if v is None else f"{v:,.1f}"
    v = data["verdict"]
    out = ["**Private: contains Qualcomm Device Cloud or QNX results. Do not share.**", ""] if data["private"] else []
    out += [f"# {v['headline']}", "", v["detail"], "", f"Generated {data['generated']}. Reference {data['reference']['name']}, "
           f"candidate {data['candidate']['name']}."]
    for t in data["targets"]:
        out += ["", f"## {t['label']}", "", f"{t['cpu'] or 'CPU unknown'}, {t['cores']} CPUs"]
        if t["gate"]:
            g = t["gate"]
            out += ["", f"Gate: **{g['verdict']}**, {g['rounds']} rounds. The reference measured against itself: "
                    f"{g['control_false_alarms']} of {g['control_benchmarks']} benchmarks moved.", "",
                    "| Status | Benchmark | Reference ns | Candidate ns | Change |", "|---|---|---:|---:|---:|"]
            out += [f"| {'watch' if r['watch'] else r['status']} | {r['label']} | {num(r['reference_ns'])} | {num(r['candidate_ns'])} | "
                    + ("-" if r["change_median"] is None else f"{r['change_median'] * 100:+.1f} %") + " |" for r in g["rows"]]
        if t["comparison"]:
            out += ["", "| API (median ns) | LoLa | iceoryx2 | Like for like |", "|---|---:|---:|---|"]
            out += [f"| {c['api']} | {num(c['lola'])} | {num(c['iceoryx2'])} | {'yes' if c['like'] else 'no'} |" for c in t["comparison"]]
        if t["scenario"]:
            out += ["", "| Load case | Topic | Library | P50 us | P95 us | P99 us | Lost |", "|---|---|---|---:|---:|---:|---:|"]
            out += [f"| {r['load_case']} | {r['topic']} | {r['library']} | {num(r['p50_us'])} | {num(r['p95_us'])} | {num(r['p99_us'])} | {r['lost']} |"
                    for r in t["scenario"]["rows"]]
    return "\n".join(out) + "\n"


def render(data):
    d = HERE / "dashboard"
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    font = base64.b64encode((d / "archivo.woff2").read_bytes()).decode()
    page = (d / "template.html").read_text(encoding="utf-8")
    for key, value in (("__TITLE__", data["verdict"]["headline"]), ("__FONT__", font), ("__DATA__", payload)):
        page = page.replace(key, value, 1)
    return page


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db")
    ap.add_argument("--out")
    ap.add_argument("--private", action="store_true", help="include the qdc-* and qnx-* results")
    ap.add_argument("--results", help="read only this results folder, and no history")
    ap.add_argument("--no-build", action="store_true", help="use the database as it is")
    a = ap.parse_args(argv)
    a.db = a.db or str(store.PRIVATE_DB if a.private else store.DEFAULT_DB)
    a.out = a.out or str(HERE / ("report-private" if a.private else "report"))
    if not a.no_build:
        store.build(a.db, private=a.private, **({"results": a.results, "history": Path(a.results) / "none"} if a.results else {}))
    data = collect(store.connect(a.db), config.load())
    data["verdict"] = dict(zip(("state", "headline", "detail"), verdict(data)))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    save_json(data, out / "data.json")
    (out / "dashboard.html").write_text(render(data), encoding="utf-8")
    (out / "report.md").write_text(markdown(data), encoding="utf-8")
    store.export_csv(a.db, out / "csv")
    print(f"{data['verdict']['headline']}\n{out / 'dashboard.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
