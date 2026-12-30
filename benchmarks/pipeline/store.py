#!/usr/bin/env python3
"""Keep all results in one SQLite database, and export its tables as CSV.

    store.py build [--db results.db] [--results results] [--history history/runs.jsonl]
    store.py export-csv [--db results.db] --out DIR
    store.py query "SELECT ..." [--db results.db]

The JSON files under results/ and history/ stay the record that is committed. The database is built
from them, so it can be deleted and rebuilt at any time. It is what dashboard.py reads.

    runs       one measured pass: target, versions, machine; variant and round for a gate run
    results    one benchmark in one run (ns)
    gates      one decision of gate.py          gate_rows  its benchmarks
    scenario   vehicle scenario: latency percentiles (us) and losses per library, case and topic
    recovery   time until data flows again after a restart (ms)
    releases   LoLa release history             profiles   folded perf stacks
Folders named qdc-* (confidential) and qnx-* (the free QNX licence forbids publishing results) are skipped. "build --private" reads them too,
into results-private.db, which is git-ignored like them.
"""
import argparse
import csv
import json
import re
import sqlite3
import sys
from pathlib import Path

import version_trend
from benchlib import load_json, read_history

HERE = Path(__file__).resolve().parent
DEFAULT_DB = HERE / "results.db"
PRIVATE_DB = HERE / "results-private.db"
SCORE = {"v0.1.3": "0.6", "v0.2.1": "0.7", "v0.3.0": "0.8", "v0.4.0": "0.9", "v0.6.0": "0.10", "v0.7.0": "1.0"}  # S-CORE releases
PRIVATE = ("qdc-", "qnx-")     # confidential, or a licence that forbids publishing
SCHEMA = """
CREATE TABLE runs(run_key TEXT PRIMARY KEY, target TEXT, run_id TEXT, timestamp TEXT, variant TEXT, round INTEGER,
    communication TEXT, iceoryx2 TEXT, cpu_model TEXT, logical_cpus INTEGER, kernel TEXT, emulated INTEGER);
CREATE TABLE results(run_key TEXT REFERENCES runs, id TEXT, library TEXT, benchmark TEXT, payload_bytes INTEGER,
    median_ns REAL, mean_ns REAL, stddev_ns REAL, cv REAL, min_ns REAL, max_ns REAL, samples INTEGER,
    PRIMARY KEY(run_key, id));
CREATE TABLE gates(target TEXT, run_id TEXT, timestamp TEXT, verdict TEXT, rounds INTEGER, reference TEXT, candidate TEXT,
    cpu_model TEXT, control_benchmarks INTEGER, control_false_alarms INTEGER, PRIMARY KEY(target, run_id));
CREATE TABLE gate_rows(target TEXT, run_id TEXT, id TEXT, library TEXT, status TEXT, reference_ns REAL, candidate_ns REAL,
    change_median REAL, change_min REAL, change_max REAL, control_change REAL, control_min REAL, control_max REAL, reason TEXT, evidence TEXT,
    PRIMARY KEY(target, run_id, id));
CREATE TABLE scenario(target TEXT, run_id TEXT, library TEXT, load_case TEXT, topic TEXT, p50_us REAL, p95_us REAL,
    p99_us REAL, max_us REAL, expected INTEGER, lost INTEGER, not_sent INTEGER, damaged INTEGER, rounds INTEGER,
    failed_rounds INTEGER, PRIMARY KEY(target, run_id, library, load_case, topic));
CREATE TABLE recovery(target TEXT, run_id TEXT, library TEXT, load_case TEXT, process TEXT, round INTEGER, ms REAL);
CREATE TABLE releases(target TEXT, run_id TEXT, position INTEGER, communication TEXT, score TEXT, id TEXT, median_ns REAL,
    step INTEGER);
CREATE TABLE profiles(target TEXT, run_id TEXT, name TEXT, stack TEXT, samples INTEGER);
CREATE INDEX results_by_id ON results(id);
"""


def insert(db, table, row):
    cols = [c[1] for c in db.execute(f"PRAGMA table_info({table})")]
    db.execute(f"INSERT OR REPLACE INTO {table} VALUES({','.join('?' * len(cols))})", [row.get(c) for c in cols])


def add_run(db, run, target=None, variant=None, round_=None):
    meta, host = run.get("meta") or {}, run.get("host") or {}
    t = meta.get("target") or {}
    target = target or t.get("name") or ("wsl2-x86_64" if host.get("wsl") else "unknown")
    key = f"{target}/{run['run_id']}"
    insert(db, "runs", {"run_key": key, "target": target, "run_id": run["run_id"], "timestamp": run["timestamp"],
                        "variant": variant, "round": round_, "communication": meta.get("communication_rev"),
                        "iceoryx2": meta.get("iceoryx2_rev"), "cpu_model": host.get("cpu_model"),
                        "logical_cpus": host.get("logical_cpus"), "kernel": host.get("kernel") or host.get("uname"),
                        "emulated": int(bool(t.get("emulated")))})
    for r in run["results"]:
        insert(db, "results", {"run_key": key, "id": r["id"], "library": r["library"], "benchmark": r["benchmark"],
                               "payload_bytes": (r.get("params") or {}).get("payload_bytes"),
                               **{f"{k}_ns": r.get(k) for k in ("median", "mean", "stddev", "min", "max")},
                               "cv": r.get("cv"), "samples": r.get("samples")})


def add_gate(db, g, target, run_id):
    insert(db, "gates", {"target": target, "run_id": run_id, "timestamp": g["timestamp"], "verdict": g["verdict"],
                         "rounds": g["rounds"], "reference": json.dumps(g["reference"]),
                         "candidate": json.dumps(g["candidate"]), "cpu_model": (g.get("host") or {}).get("cpu_model"),
                         "control_benchmarks": g["control"]["benchmarks"],
                         "control_false_alarms": len(g["control"]["false_alarms"])})
    for r in g["rows"]:
        insert(db, "gate_rows", {**r, "target": target, "run_id": run_id})


def add_scenario(db, results, target, run_id):
    for library, cases in results.items():
        for case, c in cases.items():
            base = {"target": target, "run_id": run_id, "library": library, "load_case": case}
            for topic, t in c["topics"].items():
                insert(db, "scenario", {**base, "topic": topic, "rounds": c["rounds"], "failed_rounds": c["failed_rounds"],
                                        **{f"{k}_us": v for k, v in (t.get("latency_us") or {}).items()},
                                        **{k: t.get(k) for k in ("expected", "lost", "not_sent", "damaged")}})
            for process, values in c["recovery_ms"].items():
                for i, ms in enumerate(values, 1):
                    insert(db, "recovery", {**base, "process": process, "round": i, "ms": ms})


def add_versions(db, folder, target, run_id):
    """Rounds of version_history.sh: r<n>/<tag>/normalized.json becomes the release history of the target."""
    runs = {}
    for f in sorted(folder.glob("r[0-9]*/v*/normalized.json")):
        runs.setdefault(f.parent.name, []).append(load_json(f))
    tags = sorted((t for t in runs if re.fullmatch(r"v[\d.]+", t)), key=lambda t: [int(n) for n in t[1:].split(".")])
    if len(tags) < 2 or len({len(runs[t]) for t in tags}) != 1:
        return
    result = version_trend.trend([(t, runs[t]) for t in tags], load_json(HERE / "baseline" / "thresholds.json"))
    for rid, item in result.items():
        for i, tag in enumerate(tags):
            row = item["steps"].get(tag) or item["steps"].get(tags[1])
            ns = row and row["b_median" if i else "a_median"]
            if ns is not None:
                insert(db, "releases", {"target": target, "run_id": run_id, "position": i, "communication": tag, "score": SCORE.get(tag),
                                        "id": rid, "median_ns": ns, "step": int(bool(i) and row["verdict"] in ("slower in all pairs", "faster in all pairs"))})


def add_folder(db, folder, target):
    """One results/<target>/<run_id> folder: whatever of the known files it holds."""
    run_id = folder.name
    for f in sorted(folder.glob("p[0-9]*/normalized.json")):      # full passes of qdc_session.sh
        add_run(db, load_json(f), target)
    for d in (folder, folder / "versions"):
        if not (folder / "gate.json").exists():
            add_versions(db, d, target, run_id)
    if (folder / "normalized.json").exists():
        add_run(db, load_json(folder / "normalized.json"), None if target == "wsl2-x86_64" else target)
    if (folder / "gate.json").exists():
        add_gate(db, load_json(folder / "gate.json"), target, run_id)
        for f in sorted(folder.glob("r[0-9]*/*/normalized.json")):
            add_run(db, load_json(f), target, f.parent.name, int(f.parent.parent.name[1:]))
    if (folder / "scenario" / "results.json").exists():
        add_scenario(db, load_json(folder / "scenario" / "results.json"), target, run_id)
    if (folder / "releases.json").exists():
        for i, rel in enumerate(load_json(folder / "releases.json")["releases"]):
            for rid, ns in rel["median_ns"].items():
                insert(db, "releases", {"target": target, "run_id": run_id, "position": i, "id": rid, "median_ns": ns,
                                        "communication": rel["communication"], "score": rel.get("score"),
                                        "step": int(rid in rel.get("step", []))})
    for f in sorted((folder / "profile").glob("*.folded")):
        for line in f.read_text(encoding="utf-8").splitlines():
            stack, _, n = line.rpartition(" ")
            insert(db, "profiles", {"target": target, "run_id": run_id, "name": f.stem, "stack": stack, "samples": int(n)})


def build(db_path, results=HERE / "results", history=HERE / "history" / "runs.jsonl", private=False):
    """Build a fresh database, then put it in place of the old one."""
    db_path = Path(db_path)
    tmp = db_path.with_name(db_path.name + ".new")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    with db:
        db.executescript(SCHEMA)
        for run in read_history(history):
            add_run(db, run)
        for target in sorted(p for p in Path(results).glob("*") if p.is_dir() and (private or not p.name.startswith(PRIVATE))):
            for folder in sorted(p for p in target.iterdir() if p.is_dir()):
                add_folder(db, folder, target.name)
    counts = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables(db)}
    db.close()
    tmp.replace(db_path)
    return counts


def tables(db):
    return [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]


def connect(db_path):
    if not Path(db_path).exists():
        raise SystemExit(f"{db_path} does not exist, run: store.py build")
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    return db


def write_csv(cursor, f):
    w = csv.writer(f)
    w.writerow([c[0] for c in cursor.description])
    w.writerows(cursor)


def export_csv(db_path, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    db = connect(db_path)
    for t in tables(db):
        with open(out / f"{t}.csv", "w", newline="", encoding="utf-8") as f:
            write_csv(db.execute(f"SELECT * FROM {t}"), f)
    return tables(db)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "export-csv", "query"])
    ap.add_argument("sql", nargs="?")
    ap.add_argument("--db")
    ap.add_argument("--private", action="store_true", help="include the qdc-* and qnx-* results")
    ap.add_argument("--results", default=str(HERE / "results"))
    ap.add_argument("--history", default=str(HERE / "history" / "runs.jsonl"))
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    a.db = a.db or str(PRIVATE_DB if a.private else DEFAULT_DB)
    if a.cmd == "build":
        print(", ".join(f"{n} {t}" for t, n in build(a.db, a.results, a.history, a.private).items()), "->", a.db)
    elif a.cmd == "export-csv":
        if not a.out:
            ap.error("export-csv needs --out DIR")
        print(f"{', '.join(export_csv(a.db, a.out))} -> {a.out}")
    else:
        if not a.sql:
            ap.error("query needs an SQL statement")
        write_csv(connect(a.db).execute(a.sql), sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
