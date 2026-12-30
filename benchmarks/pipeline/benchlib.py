"""Shared helpers for the benchmark pipeline: the normalized result schema, statistics,
host information and JSON input/output. Python 3 standard library only.

Normalized run (one JSON document per benchmark run):

    {
      "schema_version": 1,
      "run_id": "20261221-190000",
      "timestamp": "2026-12-21T19:00:00+05:30",
      "host": {...},              # CPU, kernel, WSL flag, ...
      "meta": {...},              # git revisions, pinned core, load average, ...
      "sources": ["lola_method_call_benchmark.json", ...],
      "results": [
        {"id": "lola/LolaMethodCallBenchmarkFixture/MethodCallRoundTrip",
         "library": "lola", "benchmark": "...", "params": {"payload_bytes": 64},
         "unit": "ns", "mean": .., "median": .., "stddev": .., "cv": .., "min": .., "max": ..,
         "samples": 10, "values": [...]}
      ]
    }

All times are in nanoseconds. cv is a fraction (0.05 means 5 %). min, max and values are
null/absent when only aggregates were available (for example console logs).
"""
import datetime
import json
import os
import platform
import re
import statistics
import subprocess

SCHEMA_VERSION = 1
UNIT_TO_NS = {"ns": 1.0, "us": 1e3, "ms": 1e6, "s": 1e9}


def _round(x, digits=3):
    return None if x is None else round(float(x), digits)


def stats_from_samples(samples):
    n = len(samples)
    mean = statistics.fmean(samples)
    stddev = statistics.stdev(samples) if n > 1 else 0.0
    return {
        "mean": mean,
        "median": statistics.median(samples),
        "stddev": stddev,
        "cv": (stddev / mean) if mean else 0.0,
        "min": min(samples),
        "max": max(samples),
        "samples": n,
    }


def result_id(library, benchmark, params):
    rid = f"{library}/{benchmark}"
    if params:
        rid += "@" + ",".join(f"{k}={params[k]}" for k in sorted(params))
    return rid


def make_result(library, benchmark, params=None, samples=None, mean=None, median=None,
                stddev=None, cv=None, n=None):
    """Build one normalized result. Explicit aggregates win over values computed from samples."""
    params = dict(params or {})
    s = stats_from_samples(samples) if samples else {}
    mean = mean if mean is not None else s.get("mean")
    median = median if median is not None else s.get("median")
    stddev = stddev if stddev is not None else s.get("stddev")
    if cv is None:
        cv = s.get("cv") if s else (stddev / mean if (stddev is not None and mean) else None)
    r = {
        "id": result_id(library, benchmark, params),
        "library": library,
        "benchmark": benchmark,
        "params": params,
        "unit": "ns",
        "mean": _round(mean),
        "median": _round(median),
        "stddev": _round(stddev),
        "cv": _round(cv, 5),
        "min": _round(s.get("min")),
        "max": _round(s.get("max")),
        "samples": n if n is not None else s.get("samples"),
    }
    if samples:
        r["values"] = [_round(v) for v in samples]
    return r


def _cpu_model():
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    try:  # Arm kernels give no name in /proc/cpuinfo
        out = subprocess.run(["lscpu"], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"}).stdout
        return re.search(r"^Model name:\s*(.+)$", out, re.M).group(1).strip()
    except (OSError, AttributeError):
        return platform.processor() or None


def host_info():
    release = platform.release()
    return {
        "os": platform.system(),
        "kernel": release,
        "machine": platform.machine(),
        "cpu_model": _cpu_model(),
        "logical_cpus": os.cpu_count(),
        "wsl": "microsoft" in release.lower(),
        "python": platform.python_version(),
    }


def now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def make_run(results, run_id=None, timestamp=None, host=None, meta=None, sources=None):
    timestamp = timestamp or now_iso()
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id or timestamp.replace(":", "").replace("-", "")[:15],
        "timestamp": timestamp,
        "host": host if host is not None else host_info(),
        "meta": meta or {},
        "sources": sources or [],
        "results": sorted(results, key=lambda r: r["id"]),
    }


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")


def append_history(run, path):
    """Append one normalized run as a single line to a JSON Lines history file."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    slim = dict(run)
    slim["results"] = [{k: v for k, v in r.items() if k != "values"} for r in run["results"]]
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(slim, separators=(",", ":")) + "\n")


def read_history(path):
    runs = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    runs.append(json.loads(line))
    return runs
