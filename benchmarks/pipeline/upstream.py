#!/usr/bin/env python3
"""Which versions a pipeline run compares, written as KEY=value lines (also for $GITHUB_OUTPUT).

    upstream.py config       the versions of config.toml
    upstream.py upstream     newest release of LoLa and iceoryx2 against the newest commit of their main branch

REF_COMM, CAND_COMM, REF_IOX and CAND_IOX from the environment win if they are set and not empty.
"""
import os
import re
import subprocess
import sys

import config

REPOS = {"COMM": "https://github.com/eclipse-score/communication.git",
         "IOX": "https://github.com/eclipse-iceoryx/iceoryx2.git"}


def ls_remote(url, *args):
    return subprocess.run(["git", "ls-remote", *args, url], capture_output=True, text=True, check=True, timeout=60).stdout


def newest_release(listing):
    """Newest vX.Y.Z in the output of git ls-remote --tags; pre-releases do not count."""
    tags = re.findall(r"refs/tags/(v\d+(?:\.\d+)+)$", listing, re.M)
    return max(tags, key=lambda t: [int(n) for n in t[1:].split(".")])


def main_commit(listing):
    return re.search(r"^([0-9a-f]{40})\s+refs/heads/main$", listing, re.M).group(1)


def plan(mode, env):
    if mode == "upstream":
        out = {}
        for key, url in REPOS.items():
            out[f"REF_{key}"] = newest_release(ls_remote(url, "--tags", "--refs"))
            out[f"CAND_{key}"] = main_commit(ls_remote(url, "--heads"))
    else:
        values = config.as_env(config.load(env={}))
        out = {k: values[k] for k in ("REF_COMM", "CAND_COMM", "REF_IOX", "CAND_IOX")}
    out |= {k: env[k] for k in out if env.get(k)}
    for k, v in out.items():
        if not re.fullmatch(r"[\w./-]+", v) or v.startswith("-"):
            raise ValueError(f"{k} is not a tag, branch or commit: {v!r}")
    return out


def main(argv):
    if argv not in (["config"], ["upstream"]):
        print(__doc__, file=sys.stderr)
        return 2
    for k, v in plan(argv[0], os.environ).items():
        print(f"{k}={v}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
