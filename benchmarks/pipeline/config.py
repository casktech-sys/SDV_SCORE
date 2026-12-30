#!/usr/bin/env python3
"""Read config.toml.

    config.py env                 shell lines for the run scripts:  eval "$(python3 config.py env)"
    config.py get reference.communication

Variables that are already set in the environment are left alone, so they win over the file.
Needs Python 3.11 (tomllib).
"""
import os
import re
import shlex
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT = HERE / "config.toml"


def short(ref):
    """A commit id as people write it, also with a suffix like +slow; tags and branches stay as they are."""
    return re.sub(r"^([0-9a-f]{7})[0-9a-f]{33}(?=$|\+)", r"\1", ref)


def load(path=None, env=os.environ):
    with open(path or env.get("BENCH_CONFIG") or DEFAULT, "rb") as f:
        cfg = tomllib.load(f)
    for key in ("reference", "candidate", "run", "lola", "iceoryx2", "gate"):
        if key not in cfg:
            raise ValueError(f"config: section [{key}] is missing")
    if cfg["run"]["rounds"] < 1:
        raise ValueError("config: run.rounds must be at least 1")
    for a in cfg["gate"].get("accepted", []):
        if not a.get("reason") or "match" not in a or "max_change" not in a:
            raise ValueError("config: every [[gate.accepted]] entry needs match, max_change and reason")
    # versions from the environment (upstream.py, library_gate.sh) win over the file
    for side, prefix in (("reference", "REF"), ("candidate", "CAND")):
        new = {lib: env.get(f"{prefix}_{key}") or cfg[side][lib] for lib, key in (("communication", "COMM"), ("iceoryx2", "IOX"))}
        if any(cfg[side][lib] != v for lib, v in new.items()):
            cfg[side] |= new | {"name": f"LoLa {short(new['communication'])}, iceoryx2 {short(new['iceoryx2'])}"}
        # one library alone (library_gate.sh): do not name a version of the other one
        if env.get("ONLY") == "lola":
            cfg[side]["name"] = f"LoLa {short(new['communication'])}"
        elif env.get("ONLY") == "iceoryx2":
            cfg[side]["name"] = f"iceoryx2 {short(new['iceoryx2'])}"
        elif env.get("ONLY") == "comparison":
            cfg[side]["name"] = f"LoLa {short(cfg['reference']['communication'])}, iceoryx2 {short(cfg['reference']['iceoryx2'])}"
    if env.get("ONLY") in ("lola", "iceoryx2"):
        other = "iceoryx2" if env["ONLY"] == "lola" else "communication"
        cfg["candidate"][other] = cfg["reference"][other]
    cfg["only"] = env.get("ONLY") or ""
    return cfg


def get(cfg, dotted):
    for part in dotted.split("."):
        cfg = cfg[part]
    return cfg


def as_env(cfg):
    join = lambda xs: " ".join(str(x) for x in xs)
    s, p = cfg.get("scenario", {}), cfg.get("profile", {})
    return {
        "REF_COMM": cfg["reference"]["communication"], "REF_IOX": cfg["reference"]["iceoryx2"],
        "CAND_COMM": cfg["candidate"]["communication"], "CAND_IOX": cfg["candidate"]["iceoryx2"],
        "CPU_CORE": cfg["run"]["cpu_core"], "ROUNDS": cfg["run"]["rounds"], "MAX_LOAD": cfg["run"]["max_load"],
        "LOLA_BENCHMARKS": join(cfg["lola"]["benchmarks"]), "LOLA_ARGS": cfg["lola"].get("args", ""),
        "LOLA_BUILD_ARGS": join(cfg["lola"].get("build_args", [])),
        "IOX_PAYLOADS": join(cfg["iceoryx2"]["payloads"]), "IOX_REPEATS": cfg["iceoryx2"]["repeats"],
        "IOX_ITERS": cfg["iceoryx2"]["iterations"],
        "SCENARIO_DURATION": s.get("duration_s", 20), "SCENARIO_ROUNDS": s.get("rounds", 1),
        "SCENARIO_CASES": join(s.get("cases", [])),
        "PROFILE_HZ": p.get("frequency_hz", 999), "PROFILE_LOLA_FILTER": p.get("lola_filter", "AllocateSend/"),
        "PROFILE_LOLA_SECONDS": p.get("lola_min_time_s", 8), "PROFILE_IOX_ITERS": p.get("iceoryx2_iterations", 12000000),
        "PROFILE_IOX_PAYLOAD": p.get("iceoryx2_payload", 64),
    }


def main(argv):
    if argv == ["env"]:
        for k, v in as_env(load()).items():
            if k not in os.environ:
                print(f"export {k}={shlex.quote(str(v))}")
        return 0
    if len(argv) == 2 and argv[0] == "get":
        print(get(load(), argv[1]))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
