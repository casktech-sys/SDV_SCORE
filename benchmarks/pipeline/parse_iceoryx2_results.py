#!/usr/bin/env python3
"""Turn the text output of the iceoryx2 crate benchmark-publish-subscribe-api into normalized results.

One log looks like:

    === ipc::Service | payload 64 B | 1000000 iters | copy=false ===
      composite (raw, ns/op):   L=115.4   LS=169.6   LSR=270.9   LSH=178.5
      isolated API (derived, ns/op):
        loan (incl. release)         115.4
        send                          54.2
        receive                      101.3
        has_samples                    8.8

Every log gives one sample per metric (the mean ns/op of one timed loop). Pass several logs of
the same configuration (run_benchmarks.sh repeats each payload IOX_REPEATS times) to get
mean/median/stddev/cv across repeats.

Result names: "<service>/composite/<L|LS|LSR|LSH>" (measured directly) and
"<service>/api/<loan|send|receive|has_samples>" (derived by subtraction: send = LS - L,
receive = LSR - LS, has_samples = LSH - LS). params: {"payload_bytes": N} (+ "copy": true when --send-copy).

Usage:  parse_iceoryx2_results.py LOG [LOG ...] [--out normalized.json]
"""
import argparse
import json
import re
import sys

from benchlib import make_result, make_run, save_json

_HDR = re.compile(r"^=== (?P<svc>\w+)::Service \| payload (?P<payload>\d+) B \| (?P<iters>\d+) iters \| copy=(?P<copy>\w+) ===")
_COMPOSITE = re.compile(r"\b(L|LS|LSR|LSH)=([-\d.]+)")
_API = re.compile(r"^\s+(loan|send|receive|has_samples)\b.*?([-\d.]+)\s*$")


def parse_text(text):
    """Return [((service, benchmark, payload, copy), value), ...] for one log."""
    out, cur = [], None
    for line in text.splitlines():
        h = _HDR.match(line.strip())
        if h:
            cur = (h["svc"], int(h["payload"]), h["copy"].lower() == "true")
            continue
        if cur is None:
            continue
        svc, payload, copy = cur
        if "composite" in line:
            for name, val in _COMPOSITE.findall(line):
                out.append(((svc, f"composite/{name}", payload, copy), float(val)))
            continue
        m = _API.match(line)
        if m:
            out.append(((svc, f"api/{m.group(1)}", payload, copy), float(m.group(2))))
    return out


def parse_logs(texts, library="iceoryx2"):
    samples, order = {}, []
    for text in texts:
        for key, val in parse_text(text):
            if key not in samples:
                samples[key] = []
                order.append(key)
            samples[key].append(val)
    results = []
    for svc, bench, payload, copy in order:
        params = {"payload_bytes": payload}
        if copy:
            params["copy"] = True
        results.append(make_result(library, f"{svc}/{bench}", params, samples=samples[(svc, bench, payload, copy)]))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("logs", nargs="+")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    texts = []
    for p in args.logs:
        with open(p, encoding="utf-8", errors="replace") as f:
            texts.append(f.read())
    run = make_run(parse_logs(texts), sources=args.logs)
    if args.out:
        save_json(run, args.out)
    else:
        json.dump(run, sys.stdout, indent=2)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
