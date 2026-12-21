#!/usr/bin/env python3
"""LoLa (S-CORE mw::com) vs iceoryx2: markdown table for the APIs that can be compared.

The LoLa api_microbenchmarks use a 5 MiB sample type (DataType = std::array<byte, 5 * MB>), so
by default they are compared with the iceoryx2 ipc service at 5 242 880 B. Both are zero copy,
so payload size hardly changes the cost (see the iceoryx2 per-payload table).

Usage:  compare_libraries.py NORMALIZED.json [--out comparison.md] [--iox-payload 5242880] [--iox-service ipc]
"""
import argparse
import sys

from benchlib import load_json

# (API, LoLa benchmark, iceoryx2 benchmark, note)
PAIRS = [
    ("Allocate / loan", "LolaAllocateSendManualTimeBenchmarkFixture/AllocateOnly", "api/loan",
     "iceoryx2 loan includes releasing the sample; LoLa AllocateOnly times only Allocate() (release is untimed)"),
    ("Send", "LolaAllocateSendManualTimeBenchmarkFixture/SendOnly", "api/send",
     "iceoryx2 value derived: LS - L"),
    ("Allocate + Send", "LolaAllocateSendBenchmarkFixture/AllocateSend", "composite/LS",
     "both measured directly"),
    ("Receive (GetNewSamples)", "LolaGetNewSamplesBenchmarkFixture/GetNewSamples", "api/receive",
     "LoLa: one GetNewSamples call, up to 25 samples, sender thread running; iceoryx2: one receive, derived LSR - LS"),
    ("Has samples (GetNumNewSamplesAvailable)", "LolaGetNumNewSamplesAvailableBenchmarkFixture/GetNumNewSamplesAvailable",
     "api/has_samples", "iceoryx2 value derived: LSH - LS; small, noisy, can reach 0"),
]

CAVEATS = [
    "Benchmarks are pinned to one CPU core on WSL2; absolute numbers are host specific. Compare runs from the same host only.",
    "iceoryx2 send, receive and has_samples are not measured alone: they are differences of composite loops "
    "(L, LS, LSR, LSH), so their noise is the sum of two measurements. has_samples is close to the noise floor.",
    "LoLa AllocateOnly/SendOnly use manual timing around a single call; iceoryx2 times a loop of 1 000 000 iterations "
    "and divides. Timer overhead (about 20-30 ns for two steady_clock reads) is included in the LoLa numbers.",
    "LoLa GetNewSamples receives up to 25 samples per call while a sender thread publishes on the same pinned core; "
    "it is not a per-sample cost.",
    "LoLa SetReceiveHandler, EventDeliveryLatency and MethodCallRoundTrip have no iceoryx2 counterpart in this set. "
    "MethodCallRoundTrip runs provider and consumer in one process, so it is not an inter-process round trip.",
    "The 18 Dec 2026 LoLa runs were taken while Bazel builds loaded the host (load average 7-19); compare against "
    "runs on an idle host before drawing conclusions.",
]


def _index(run):
    return {(r["library"], r["benchmark"], r.get("params", {}).get("payload_bytes")): r for r in run["results"]}


def _med(r):
    if r is None:
        return None
    return r.get("median") if r.get("median") is not None else r.get("mean")


def _fmt(v):
    return "n/a" if v is None else f"{v:,.1f}"


def _cv(r):
    return "" if r is None or r.get("cv") is None else f" (cv {r['cv'] * 100:.1f} %)"


def build_markdown(run, iox_payload=5242880, iox_service="ipc"):
    idx = _index(run)
    lines = [
        f"# LoLa vs iceoryx2 ({run.get('run_id')}, {run.get('timestamp')})",
        "",
        f"Median ns per call. LoLa: 5 MiB sample type. iceoryx2: `{iox_service}` service, payload {iox_payload:,} B, copy=false.",
        "",
        "| API | LoLa ns | iceoryx2 ns | LoLa / iceoryx2 | Note |",
        "|---|---:|---:|---:|---|",
    ]
    for api, lola_b, iox_b, note in PAIRS:
        lr = idx.get(("lola", lola_b, None))
        ir = idx.get(("iceoryx2", f"{iox_service}/{iox_b}", iox_payload))
        lv, iv = _med(lr), _med(ir)
        ratio = f"{lv / iv:.2f}x" if lv is not None and iv else "n/a"
        lines.append(f"| {api} | {_fmt(lv)}{_cv(lr)} | {_fmt(iv)}{_cv(ir)} | {ratio} | {note} |")

    payloads = sorted({k[2] for k in idx if k[0] == "iceoryx2" and k[2] is not None})
    if payloads:
        lines += ["", f"## iceoryx2 by payload (median ns, `{iox_service}`)", "",
                  "| API | " + " | ".join(f"{p:,} B" for p in payloads) + " |",
                  "|---|" + "---:|" * len(payloads)]
        for b in ("api/loan", "api/send", "api/receive", "api/has_samples",
                  "composite/L", "composite/LS", "composite/LSR", "composite/LSH"):
            vals = [_fmt(_med(idx.get(("iceoryx2", f"{iox_service}/{b}", p)))) for p in payloads]
            lines.append(f"| {b} | " + " | ".join(vals) + " |")

    other = sorted(r["benchmark"] for r in run["results"]
                   if r["library"] == "lola" and r["benchmark"] not in {p[1] for p in PAIRS})
    if other:
        lines += ["", "## LoLa benchmarks without a counterpart (median ns)", "", "| Benchmark | ns | cv |", "|---|---:|---:|"]
        for b in other:
            r = idx[("lola", b, None)]
            cv = "" if r.get("cv") is None else "%.1f %%" % (r["cv"] * 100)
            lines.append(f"| {b} | {_fmt(_med(r))} | {cv} |")

    lines += ["", "## Caveats", ""] + [f"- {c}" for c in CAVEATS]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("normalized")
    ap.add_argument("--out")
    ap.add_argument("--iox-payload", type=int, default=5242880)
    ap.add_argument("--iox-service", default="ipc")
    args = ap.parse_args(argv)
    md = build_markdown(load_json(args.normalized), args.iox_payload, args.iox_service)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(md)
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
