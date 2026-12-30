#!/usr/bin/env python3
"""Dashboard with one run only, over all machines that took part in it.

    report_run.py <run id> --out DIR        reads results/*/<run id>

Used by library_gate.sh and compare_run.sh. Versions and ONLY come from the environment (config.py).
"""
import argparse
import sys
import tempfile
from pathlib import Path

import dashboard

HERE = Path(__file__).resolve().parent


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_id")
    ap.add_argument("--out", required=True)
    ap.add_argument("--results", default=str(HERE / "results"))
    a = ap.parse_args(argv)
    folders = [d for d in sorted(Path(a.results).resolve().glob(f"*/{a.run_id}")) if d.is_dir()]
    if not folders:
        print(f"no results of run {a.run_id}", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        for d in folders:
            Path(tmp, d.parent.name).mkdir()
            Path(tmp, d.parent.name, d.name).symlink_to(d)
        return dashboard.main(["--results", tmp, "--db", str(Path(tmp, "results.db")), "--out", a.out])


if __name__ == "__main__":
    sys.exit(main())
