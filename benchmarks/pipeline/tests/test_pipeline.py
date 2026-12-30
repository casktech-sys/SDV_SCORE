"""Self-tests for the benchmark pipeline. No benchmark binaries needed.

Run:  python3 -m unittest discover -s tests -v      (from benchmarks/pipeline)
  or  make test
"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import compare_libraries  # noqa: E402
import detect_regression  # noqa: E402
import normalize  # noqa: E402
from benchlib import append_history, make_result, read_history  # noqa: E402
from parse_criterion_results import parse_criterion_dir  # noqa: E402
from parse_gbench_results import gbench_console_to_json, parse_gbench_json, split_name  # noqa: E402
from parse_iceoryx2_results import parse_logs  # noqa: E402

DATA = HERE / "data"

GBENCH_JSON = {
    "context": {"date": "2026-12-21T19:00:00+05:30", "load_avg": [0.1, 0.2, 0.3]},
    "benchmarks": [
        {"name": "F/Lat/repeats:3/real_time", "run_name": "F/Lat/repeats:3/real_time", "run_type": "iteration",
         "repetitions": 3, "repetition_index": i, "iterations": 1000, "real_time": t, "cpu_time": t,
         "time_unit": "us", "one_way_delivery_ns": c}
        for i, (t, c) in enumerate([(1.0, 800.0), (1.2, 900.0), (1.1, 850.0)])
    ] + [
        {"name": "F/Lat/repeats:3/real_time_mean", "run_name": "F/Lat/repeats:3/real_time", "run_type": "aggregate",
         "aggregate_name": "mean", "repetitions": 3, "real_time": 1.1, "cpu_time": 1.1, "time_unit": "us",
         "one_way_delivery_ns": 850.0},
        {"name": "F/Lat/repeats:3/real_time_cv", "run_name": "F/Lat/repeats:3/real_time", "run_type": "aggregate",
         "aggregate_name": "cv", "aggregate_unit": "percentage", "repetitions": 3, "real_time": 0.0909,
         "cpu_time": 0.0909, "time_unit": "us", "one_way_delivery_ns": 0.0588},
    ],
}

GBENCH_CONSOLE = """\
2026-12-18T15:18:54+05:30
Load Average: 10.40, 6.82, 2.79
Benchmark                                                       Time             CPU   Iterations UserCounters...
F/EventDeliveryLatency/repeats:10/process_time/real_time/threads:1_mean        17148 ns        17654 ns           10 one_way_delivery_ns=14.3325k
F/EventDeliveryLatency/repeats:10/process_time/real_time/threads:1_median      17195 ns        17503 ns           10 one_way_delivery_ns=14.3846k
F/EventDeliveryLatency/repeats:10/process_time/real_time/threads:1_stddev        523 ns          362 ns           10 one_way_delivery_ns=441.027
F/EventDeliveryLatency/repeats:10/process_time/real_time/threads:1_cv           3.05 %          2.05 %            10 one_way_delivery_ns=3.08%
"""

IOX_LOG = """
=== ipc::Service | payload 64 B | 1000000 iters | copy=false ===
  composite (raw, ns/op):   L={L}   LS=169.6   LSR=270.9   LSH=178.5
  isolated API (derived, ns/op):
    loan (incl. release)         {L}
    send                          54.2
    receive                      101.3
    has_samples                    8.8
"""


def by_id(results):
    return {r["id"]: r for r in results}


class ParserTests(unittest.TestCase):
    def test_split_name(self):
        self.assertEqual(split_name("F/Name/64/repeats:10/process_time/real_time/threads:1"), ("F/Name", {"arg0": 64}))
        self.assertEqual(split_name("BM_x/8"), ("BM_x", {"arg0": 8}))

    def test_gbench_json(self):
        res = by_id(parse_gbench_json(GBENCH_JSON))
        lat = res["lola/F/Lat"]
        self.assertEqual(lat["samples"], 3)
        self.assertAlmostEqual(lat["mean"], 1100.0)      # us -> ns, aggregate wins
        self.assertAlmostEqual(lat["median"], 1100.0)    # computed from samples
        self.assertAlmostEqual(lat["cv"], 0.0909)        # cv stays a fraction
        self.assertEqual((lat["min"], lat["max"]), (1000.0, 1200.0))
        cnt = res["lola/F/Lat/one_way_delivery_ns"]
        self.assertAlmostEqual(cnt["mean"], 850.0)
        self.assertAlmostEqual(cnt["cv"], 0.0588)

    def test_gbench_console(self):
        res = by_id(parse_gbench_json(gbench_console_to_json(GBENCH_CONSOLE)))
        lat = res["lola/F/EventDeliveryLatency"]
        self.assertEqual((lat["mean"], lat["median"], lat["stddev"]), (17148.0, 17195.0, 523.0))
        self.assertAlmostEqual(lat["cv"], 0.0305)
        self.assertEqual(lat["samples"], 10)
        self.assertIsNone(lat["min"])
        cnt = res["lola/F/EventDeliveryLatency/one_way_delivery_ns"]
        self.assertAlmostEqual(cnt["mean"], 14332.5)
        self.assertAlmostEqual(cnt["cv"], 0.0308)

    def test_iceoryx2_repeats(self):
        res = by_id(parse_logs([IOX_LOG.format(L="115.0"), IOX_LOG.format(L="125.0")]))
        loan = res["iceoryx2/ipc/api/loan@payload_bytes=64"]
        self.assertEqual(loan["samples"], 2)
        self.assertAlmostEqual(loan["mean"], 120.0)
        self.assertIn("iceoryx2/ipc/composite/LSR@payload_bytes=64", res)
        self.assertEqual(len(res), 8)

    def test_criterion(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "group" / "bench" / "new"
            p.mkdir(parents=True)
            est = {k: {"point_estimate": v} for k, v in (("mean", 10.0), ("median", 9.5), ("std_dev", 1.0))}
            (p / "estimates.json").write_text(json.dumps(est))
            (p / "sample.json").write_text(json.dumps({"iters": [10, 20], "times": [100.0, 180.0]}))
            r = parse_criterion_dir(d, "iceoryx2")[0]
            self.assertEqual(r["id"], "iceoryx2/group/bench")
            self.assertEqual((r["mean"], r["median"], r["samples"], r["min"]), (10.0, 9.5, 2, 9.0))

    def test_normalize_dir_and_history(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "lola_x.json").write_text(json.dumps(GBENCH_JSON))
            (Path(d) / "lola_y_run.log").write_text(GBENCH_CONSOLE)
            (Path(d) / "iox2_api_p64_r1.log").write_text(IOX_LOG.format(L="115.0"))
            run = normalize.normalize_dir(d, run_id="t")
            ids = {r["id"] for r in run["results"]}
            self.assertIn("lola/F/Lat", ids)
            self.assertIn("lola/F/EventDeliveryLatency", ids)
            self.assertIn("iceoryx2/ipc/api/send@payload_bytes=64", ids)
            self.assertEqual(run["meta"]["load_avg_at_start"]["lola_y"], [10.4, 6.82, 2.79])
            hist = os.path.join(d, "h", "runs.jsonl")
            append_history(run, hist)
            append_history(run, hist)
            self.assertEqual(len(read_history(hist)), 2)


class RegressionTests(unittest.TestCase):
    def setUp(self):
        with open(DATA / "baseline.json") as f:
            self.base = json.load(f)
        with open(DATA / "current_with_regression.json") as f:
            self.cur = json.load(f)

    def test_statuses(self):
        rep = detect_regression.compare_runs(self.base, self.cur)
        st = {r["id"]: r["status"] for r in rep["rows"]}
        self.assertEqual(st["lola/Fixture/Stable"], "ok")           # +3 % < 5 %
        self.assertEqual(st["lola/Fixture/Regressed"], "regression")  # +20 %
        self.assertEqual(st["lola/Fixture/Noisy"], "ok")            # +15 % < 2 x cv 10 %
        self.assertEqual(st["lola/Fixture/Faster"], "improved")     # -20 %
        self.assertEqual(st["lola/Fixture/Gone"], "missing")
        self.assertEqual(st["lola/Fixture/Brand_new"], "new")
        self.assertEqual(st["iceoryx2/ipc/api/has_samples@payload_bytes=64"], "ok")  # +140 % but < 1 ns
        self.assertEqual(rep["summary"]["regression"], 1)

    def test_rules(self):
        rules = [{"match": "lola/*Regressed", "threshold": 0.5}]
        rep = detect_regression.compare_runs(self.base, self.cur, rules=rules)
        self.assertEqual(rep["summary"]["regression"], 0)
        rules = [{"match": "lola/*Regressed", "ignore": True}]
        rep = detect_regression.compare_runs(self.base, self.cur, rules=rules)
        self.assertEqual({r["id"]: r["status"] for r in rep["rows"]}["lola/Fixture/Regressed"], "ignored")

    def test_cli_exit_codes_and_reports(self):
        with tempfile.TemporaryDirectory() as d:
            js, md = os.path.join(d, "r.json"), os.path.join(d, "r.md")
            with redirect_stdout(io.StringIO()):
                rc = detect_regression.main([str(DATA / "baseline.json"), str(DATA / "current_with_regression.json"),
                                             "--json-out", js, "--md-out", md])
                self.assertEqual(rc, 1)
                self.assertEqual(detect_regression.main([str(DATA / "baseline.json"), str(DATA / "baseline.json")]), 0)
                self.assertEqual(detect_regression.main([str(DATA / "baseline.json"), str(DATA / "current_with_regression.json"),
                                                         "--threshold", "0.5"]), 0)
                self.assertEqual(detect_regression.main([str(DATA / "baseline.json"), str(DATA / "current_with_regression.json"),
                                                         "--threshold", "0.5", "--fail-on-missing"]), 1)
            self.assertIn("REGRESSION", Path(md).read_text())
            self.assertEqual(json.loads(Path(js).read_text())["summary"]["regression"], 1)


class CompareTests(unittest.TestCase):
    def test_table(self):
        run = {"run_id": "t", "timestamp": "x", "results": [
            make_result("lola", "LolaAllocateSendManualTimeBenchmarkFixture/AllocateOnly", {}, samples=[200.0, 210.0]),
            make_result("iceoryx2", "ipc/api/loan", {"payload_bytes": 5242880}, samples=[100.0]),
            make_result("lola", "LolaMethodCallBenchmarkFixture/MethodCallRoundTrip", {}, samples=[160.0]),
        ]}
        md = compare_libraries.build_markdown(run)
        self.assertIn("| Allocate / loan | 205.0", md)
        self.assertIn("2.05x", md)
        self.assertIn("MethodCallRoundTrip", md)
        self.assertIn("## Caveats", md)


if __name__ == "__main__":
    unittest.main()
