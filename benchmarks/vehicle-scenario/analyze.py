#!/usr/bin/env python3
"""Turn the records of run_scenario.sh into a report.

    python3 analyze.py <out_dir> [--check]    writes <out_dir>/results.json and <out_dir>/report.md

--check ends with status 1 if the library did not work: a process failed, a message arrived damaged,
data never came back after a restart, or more than 1 % of a topic was lost while no core was overloaded.

Latency is the time from just before send() in the publisher process to the moment the subscriber
process holds the sample. Only samples sent in the steady part of a run count (first 2 s and last
0.5 s left out). A subscriber that is itself the fault (the slow recorder, the killed display) is
left out of the latency and loss figures: the question is what happens to the others.
Python 3 standard library only.
"""
import json
import struct
import sys
from pathlib import Path

TOPICS = ["camera", "radar", "state", "diag"]
CASES = ["idle", "busy", "slow_sub", "crash_sub", "crash_pub"]
FAULTY = {"slow_sub": "recorder", "crash_sub": "display"}
MAX_LOST = 0.01
WARMUP_NS, TAIL_NS = 2_000_000_000, 500_000_000


def read_records(path):
    """[(seq, t_send, t_done, status)]; unused records (first word 0) end the file."""
    out = []
    for first, t_send, t_done, status in struct.iter_unpack("=4Q", Path(path).read_bytes()):
        if first == 0:
            break
        out.append((first - 1, t_send, t_done, status))
    return out


def percentile(ordered, q):
    """Nearest-rank percentile of a sorted list."""
    if not ordered:
        return None
    return ordered[max(0, -(-len(ordered) * q // 100) - 1)]


def analyze_run(folder, case, duration_s):
    folder = Path(folder)
    events = {k: int(v) for k, v in (l.split() for l in (folder / "events.txt").read_text().splitlines())}
    lo = events["start"] + WARMUP_NS
    hi = events["start"] + duration_s * 1_000_000_000 - TAIL_NS
    run = {"failed": (folder / "failed.txt").exists(), "topics": {}, "recovery_ms": {}}
    for topic in TOPICS:
        sent, not_sent, send_ns = set(), 0, []
        for f in sorted(folder.glob(f"pub_{topic}.*.rec")):
            for seq, t_send, t_done, status in read_records(f):
                if lo <= t_send < hi:
                    if status in (0, 3):  # 3: sent, but a subscriber could not be notified
                        sent.add(seq)
                        send_ns.append(t_done - t_send)
                    else:
                        not_sent += 1
        t = {"sent": len(sent), "not_sent": not_sent, "send_ns": send_ns, "latency_ns": [],
             "expected": 0, "lost": 0, "damaged": 0, "subscribers": {}}
        for f in sorted(folder.glob(f"sub_*.{topic}.rec")):
            name, incarnation = f.name[len("sub_"):].split(".")[:2]
            records = read_records(f)
            t["damaged"] += sum(1 for r in records if r[3])
            if name == FAULTY.get(case):
                continue
            got = [r for r in records if r[0] in sent]
            unique = {r[0] for r in got}
            latency = [r[2] - r[1] for r in got]
            t["latency_ns"] += latency
            t["expected"] += len(sent)
            t["lost"] += len(sent) - len(unique)
            t["subscribers"][name] = {"received": len(unique), "lost": len(sent) - len(unique),
                                      "repeated": len(got) - len(unique)}
            if case == "crash_pub" and topic == "radar":
                back = [r[2] for r in records if r[0] >> 32 == 1]
                run["recovery_ms"][name] = (min(back) - events["restart"]) / 1e6 if back else None
        run["topics"][topic] = t
    if case == "crash_sub":
        back = read_records(folder / "sub_display.1.camera.rec")
        run["recovery_ms"]["display"] = (back[0][2] - events["restart"]) / 1e6 if back else None
    return run


def summarize(runs):
    out = {"rounds": len(runs), "failed_rounds": sum(r["failed"] for r in runs), "topics": {}, "recovery_ms": {}}
    for topic in TOPICS:
        ts = [r["topics"][topic] for r in runs]
        latency = sorted(x for t in ts for x in t["latency_ns"])
        send = sorted(x for t in ts for x in t["send_ns"])
        out["topics"][topic] = {
            **{k: sum(t[k] for t in ts) for k in ("sent", "not_sent", "expected", "lost", "damaged")},
            "latency_us": {f"p{q}": percentile(latency, q) / 1000 for q in (50, 95, 99)} | {"max": latency[-1] / 1000}
            if latency else None,
            "send_p50_us": percentile(send, 50) / 1000 if send else None,
        }
    for name in sorted({n for r in runs for n in r["recovery_ms"]}):
        out["recovery_ms"][name] = [r["recovery_ms"].get(name) for r in runs]
    return out


def problems(results):
    out = []
    for lib, cases in results.items():
        for case, c in cases.items():
            where = f"{lib}, {case}"
            if c["failed_rounds"]:
                out.append(f"{where}: a process failed")
            for topic, t in c["topics"].items():
                if not t["expected"]:
                    out.append(f"{where}: no {topic} message was sent")
                elif t["lost"] > MAX_LOST * t["expected"] and case != "busy":
                    out.append(f"{where}: {t['lost']} of {t['expected']} {topic} messages lost")
                if t["damaged"]:
                    out.append(f"{where}: {t['damaged']} {topic} messages damaged")
            out += [f"{where}: {name} received nothing after the restart" for name, ms in c["recovery_ms"].items() if None in ms]
    return out


def num(x):
    return "none" if x is None else f"{x:,.1f}" if x < 100 else f"{x:,.0f}"


def report(results, info):
    lines = ["# Vehicle scenario results", "", "```", info.strip(), "```", ""]
    titles = {"idle": "Idle machine", "busy": "One busy loop per core", "slow_sub": "Slow recorder (figures of the others)",
              "crash_sub": "Display killed and restarted (figures of the others)",
              "crash_pub": "Radar publisher killed and restarted"}
    for case in CASES:
        libs = [lib for lib in results if case in results[lib]]
        if not libs:
            continue
        lines += [f"## {titles[case]}", "",
                  "| Topic | Library | P50 us | P95 us | P99 us | Max us | Lost | Not sent |",
                  "|---|---|---:|---:|---:|---:|---:|---:|"]
        for topic in TOPICS:
            for lib in libs:
                t = results[lib][case]["topics"][topic]
                l = t["latency_us"] or dict.fromkeys(("p50", "p95", "p99", "max"))
                lines.append(f"| {topic} | {lib} | " + " | ".join(num(l[k]) for k in ("p50", "p95", "p99", "max"))
                             + f" | {t['lost']} of {t['expected']} | {t['not_sent']} |")
        lines.append("")
        for lib in libs:
            c = results[lib][case]
            for name, values in c["recovery_ms"].items():
                lines.append(f"- {lib}: {name} received data again after (ms, per round): "
                             + ", ".join("never" if v is None else num(v) for v in values))
            damaged = sum(t["damaged"] for t in c["topics"].values())
            if damaged:
                lines.append(f"- {lib}: **{damaged} samples had wrong content**")
            if c["failed_rounds"]:
                lines.append(f"- {lib}: **a process failed in {c['failed_rounds']} of {c['rounds']} rounds, see failed.txt**")
        if lines[-1]:
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv):
    check = "--check" in argv
    argv = [a for a in argv if a != "--check"]
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    out = Path(argv[0])
    info = (out / "info.txt").read_text()
    duration = int(dict(l.split(": ", 1) for l in info.splitlines() if ": " in l)["duration_s"])
    results = {}
    for lib in ("lola", "iceoryx2"):
        for case in CASES:
            folders = sorted((out / lib / case).glob("r*"))
            if folders:
                results.setdefault(lib, {})[case] = summarize([analyze_run(f, case, duration) for f in folders])
    if not results:
        print(f"no records in {out}", file=sys.stderr)
        return 2
    (out / "results.json").write_text(json.dumps(results, indent=1) + "\n")
    (out / "report.md").write_text(report(results, info))
    print((out / "report.md").read_text())
    if check and (bad := problems(results)):
        print("Not working:\n" + "\n".join(f"- {b}" for b in bad), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
