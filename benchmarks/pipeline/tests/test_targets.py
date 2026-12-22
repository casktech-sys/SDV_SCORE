"""Self-tests for target (board) support: run_benchmarks.sh command generation in DRY_RUN mode,
per-target meta.json, baselines merged from several runs, and the cross-target guard.

Run:  python3 -m unittest discover -s tests -v      (from benchmarks/pipeline)
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIPE = HERE.parent
sys.path.insert(0, str(PIPE))

import detect_regression  # noqa: E402
import make_baseline  # noqa: E402
import normalize  # noqa: E402
from benchlib import make_result, make_run  # noqa: E402

HAS_BASH = shutil.which("bash") is not None and os.path.exists("/proc/loadavg")


def dry_run(env_extra, out):
    env = dict(os.environ, DRY_RUN="1", OUT=str(out), RUN_ID="t1", IOX_PAYLOADS="64", IOX_REPEATS="2",
               LOLA_BENCHMARKS="lola_method_call_benchmark", LOLA_BIN_DIR="/bins/lola", COMM_WT="/comm",
               IOX_BIN="/bins/iox/benchmark-publish-subscribe-api", **env_extra)
    for k in ("TARGET", "TARGET_NAME", "PIN_CMD"):
        if k not in env_extra:
            env.pop(k, None)
    p = subprocess.run(["bash", str(PIPE / "run_benchmarks.sh")], env=env, capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout + p.stderr


@unittest.skipUnless(HAS_BASH, "needs bash and /proc (Linux)")
class RunBenchmarksDryRun(unittest.TestCase):
    def test_ssh_target(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = dry_run({"TARGET": "root@board1", "CPU_CORE": "3", "REMOTE_DIR": "/data/bench"}, d)
            self.assertEqual(rc, 0, out)
            self.assertIn("+ ssh root@board1 mkdir -p /data/bench", out)
            self.assertIn("+ scp -q /bins/lola/lola_method_call_benchmark root@board1:/data/bench/", out)
            # the mw::com config is read relative to the working folder, so it is copied along
            self.assertIn("+ scp -q -r /comm/score/mw/com/performance_benchmarks/api_microbenchmarks/config "
                          "root@board1:/data/bench/score/mw/com/performance_benchmarks/api_microbenchmarks/", out)
            self.assertIn("cd /data/bench && taskset -c 3 ./lola_method_call_benchmark "
                          "--benchmark_out=/data/bench/lola_method_call_benchmark.json", out)
            self.assertIn("+ scp -q root@board1:/data/bench/lola_method_call_benchmark.json", out)
            # iceoryx2 pins itself: no taskset in front of it
            self.assertIn("cd /data/bench && ./benchmark-publish-subscribe-api --bench-all -i 1000000 -p 64 --cpu-core 3", out)
            self.assertEqual(out.count("--bench-all"), 2)
            meta = json.loads((Path(d) / "meta.json").read_text())
            self.assertEqual(meta["target"]["name"], "board1")
            self.assertEqual(meta["target"]["kind"], "ssh")
            self.assertEqual(meta["cpu_core"], 3)

    def test_qnx_pin_and_name(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = dry_run({"TARGET": "root@qnx-rpi4", "TARGET_NAME": "rpi4-qnx8", "PIN_CMD": "on -C {core}"}, d)
            self.assertEqual(rc, 0, out)
            self.assertIn("on -C 2 ./lola_method_call_benchmark", out)
            self.assertEqual(json.loads((Path(d) / "meta.json").read_text())["target"]["name"], "rpi4-qnx8")

    def test_remote_env(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = dry_run({"TARGET": "root@b", "REMOTE_ENV": "LD_LIBRARY_PATH=/x/lib"}, d)
            self.assertEqual(rc, 0, out)
            self.assertIn("env LD_LIBRARY_PATH=/x/lib taskset -c 2 ./lola_method_call_benchmark", out)
            self.assertIn("env LD_LIBRARY_PATH=/x/lib ./benchmark-publish-subscribe-api --bench-all", out)

    def test_adb_target(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = dry_run({"TARGET": "adb:abc123"}, d)
            self.assertEqual(rc, 0, out)
            self.assertIn("+ adb -s abc123 push /bins/lola/lola_method_call_benchmark /tmp/sdv-bench/", out)
            self.assertIn("+ adb -s abc123 pull /tmp/sdv-bench/lola_method_call_benchmark.json", out)
            self.assertEqual(json.loads((Path(d) / "meta.json").read_text())["target"]["name"], "adb-abc123")

    def test_qemu_target(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = dry_run({"TARGET": "qemu-aarch64", "QEMU_SYSROOT": "/sysroot", "QEMU_LIB_PATH": "/libs"}, d)
            self.assertEqual(rc, 0, out)
            self.assertIn("cd /comm && taskset -c 2 qemu-aarch64-static -L /sysroot -E LD_LIBRARY_PATH=/libs "
                          "/bins/lola/lola_method_call_benchmark", out)
            self.assertNotIn("scp", out)
            meta = json.loads((Path(d) / "meta.json").read_text())
            self.assertTrue(meta["target"]["emulated"])

    def test_relative_out_becomes_absolute(self):
        # the LoLa binaries start in the communication worktree, so a relative OUT would make
        # --benchmark_out point into the wrong folder (bug seen on 22 Dec 2026)
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, DRY_RUN="1", OUT="rel/out", RUN_ID="t", COMM_WT="/comm",
                       LOLA_BENCHMARKS="lola_method_call_benchmark", LOLA_BIN_DIR="/bins/lola", SKIP_ICEORYX="1")
            env.pop("TARGET", None)
            p = subprocess.run(["bash", str(PIPE / "run_benchmarks.sh")], env=env, cwd=d,
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn(f"--benchmark_out={os.path.realpath(d)}/rel/out/lola_method_call_benchmark.json", p.stdout)

    def test_local_default(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = dry_run({}, d)
            self.assertEqual(rc, 0, out)
            self.assertIn("taskset -c 2 /bins/lola/lola_method_call_benchmark --benchmark_out=" + d, out)
            self.assertEqual(json.loads((Path(d) / "meta.json").read_text())["target"]["kind"], "local")


def _run(target, values, run_id):
    run = make_run([make_result("lola", "F/X", {}, samples=values),
                    make_result("iceoryx2", "ipc/api/send", {"payload_bytes": 64}, samples=[v / 10 for v in values])],
                   run_id=run_id, host={})
    run["meta"]["target"] = {"name": target, "kind": "ssh"}
    return run


class BaselineAndTargetTests(unittest.TestCase):
    def test_merge_pools_values(self):
        b = make_baseline.merge_runs([_run("b1", [100.0, 102.0], "r1"), _run("b1", [104.0, 106.0], "r2")])
        r = {x["id"]: x for x in b["results"]}["lola/F/X"]
        self.assertEqual(r["samples"], 4)
        self.assertAlmostEqual(r["mean"], 103.0)
        self.assertEqual((r["min"], r["max"]), (100.0, 106.0))
        self.assertEqual(b["meta"]["merged_from"], ["r1", "r2"])
        self.assertEqual(b["meta"]["target"]["name"], "b1")

    def test_merge_refuses_mixed_targets(self):
        with self.assertRaises(ValueError):
            make_baseline.merge_runs([_run("b1", [1.0], "r1"), _run("b2", [1.0], "r2")])

    def test_cross_target_guard(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.json", Path(d) / "b.json"
            a.write_text(json.dumps(_run("laptop", [100.0, 101.0], "a")))
            b.write_text(json.dumps(_run("board", [100.0, 101.0], "b")))
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(detect_regression.main([str(a), str(b)]), 2)
                self.assertEqual(detect_regression.main([str(a), str(b), "--allow-cross-target"]), 0)
                self.assertEqual(detect_regression.main([str(a), str(a)]), 0)

    def test_normalize_uses_target_host(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "iox2_api_p64_r1.log").write_text(
                "=== ipc::Service | payload 64 B | 10 iters | copy=false ===\n"
                "  composite (raw, ns/op):   L=1.0   LS=2.0   LSR=3.0   LSH=2.5\n")
            (Path(d) / "meta.json").write_text(json.dumps({
                "run_id": "x", "target": {"name": "board", "kind": "ssh"},
                "host": {"uname": "Linux 6.1 aarch64", "cpu_model": "Cortex-A78AE"}}))
            run = normalize.normalize_dir(d)
            self.assertEqual(run["host"], {"uname": "Linux 6.1 aarch64", "cpu_model": "Cortex-A78AE"})
            self.assertEqual(run["meta"]["target"]["name"], "board")


if __name__ == "__main__":
    unittest.main()
