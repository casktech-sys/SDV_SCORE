"""Tests for config.py, gate.py, flamegraph.py, store.py and dashboard.py."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import config  # noqa: E402
import dashboard  # noqa: E402
import flamegraph  # noqa: E402
import gate  # noqa: E402
import store  # noqa: E402
import upstream  # noqa: E402
from benchlib import make_result, make_run, save_json  # noqa: E402

TH = {"default": 0.05, "cv_factor": 2.0, "min_abs_ns": 1.0}


def run(values, run_id="r", target="t1", tag="v1"):
    res = [make_result("lola", n, samples=[v, v * 1.001, v * 0.999]) for n, v in values.items()]
    return make_run(res, run_id=run_id, timestamp="2026-12-30T10:00:00+00:00", host={"cpu_model": "cpu", "logical_cpus": 4},
                    meta={"target": {"name": target}, "communication_rev": tag, "iceoryx2_rev": "v0.5.0"})


def decide(ref, ctrl, cand, **kw):
    return gate.decide([run(r) for r in ref], [run(r) for r in ctrl], [run(r) for r in cand], TH, **kw)


class Config(unittest.TestCase):
    def test_file_is_valid_and_environment_wins(self):
        cmd = [sys.executable, str(HERE / "config.py"), "env"]
        script = f'eval "$({" ".join(cmd)})"; echo "$CPU_CORE $REF_COMM"'
        out = subprocess.run(["bash", "-c", script], env={**os.environ, "CPU_CORE": "7"}, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.split(), ["7", config.load()["reference"]["communication"]])


class Upstream(unittest.TestCase):
    def test_newest_release_and_main_commit(self):
        tags = "a\trefs/tags/v0.9.3\nb\trefs/tags/v0.11.0\nc\trefs/tags/v0.12.0-rc1\nd\trefs/tags/v0.10.1\n"
        self.assertEqual(upstream.newest_release(tags), "v0.11.0")
        sha = "9" * 40
        self.assertEqual(upstream.main_commit(f"{sha}\trefs/heads/main\n{'1' * 40}\trefs/heads/main-old\n"), sha)

    def test_environment_wins_and_odd_versions_are_refused(self):
        self.assertEqual(upstream.plan("config", {"CAND_COMM": "abc", "REF_COMM": ""})["CAND_COMM"], "abc")
        for bad in ("--upload-pack=x", "v1; rm", "a b"):
            with self.assertRaises(ValueError):
                upstream.plan("config", {"CAND_COMM": bad})

    def test_config_names_the_versions_from_the_environment(self):
        cfg = config.load(env={"CAND_IOX": "a" * 40})
        self.assertEqual(cfg["candidate"]["iceoryx2"], "a" * 40)
        self.assertIn("iceoryx2 aaaaaaa", cfg["candidate"]["name"])
        cfg = config.load(env={"ONLY": "iceoryx2", "REF_IOX": "a" * 40, "CAND_IOX": "a" * 40 + "+slow"})
        self.assertEqual((cfg["reference"]["name"], cfg["candidate"]["name"]), ("iceoryx2 aaaaaaa", "iceoryx2 aaaaaaa+slow"))


class RunBenchmarks(unittest.TestCase):
    def test_machine_without_a_cpu_name_in_proc_cpuinfo(self):
        """Arm kernels do not list a model name; the run must not stop there."""
        with tempfile.TemporaryDirectory() as d:
            stub = Path(d, "grep")
            stub.write_text('#!/bin/sh\ncase "$*" in *"model name"*) exit 1;; esac\nexec /usr/bin/grep "$@"\n')
            stub.chmod(0o755)
            env = {**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "SKIP_LOLA": "1", "SKIP_ICEORYX": "1", "OUT": f"{d}/out"}
            p = subprocess.run(["bash", str(HERE / "run_benchmarks.sh")], env=env, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(Path(d, "out", "meta.json").exists())


class Gate(unittest.TestCase):
    def status(self, g, name):
        return next(r for r in g["rows"] if r["id"] == f"lola/{name}")["status"]

    def test_same_speed_passes(self):
        g = decide([{"a": 100}] * 3, [{"a": 101}] * 3, [{"a": 99}] * 3)
        self.assertEqual((g["verdict"], self.status(g, "a")), ("pass", "ok"))

    def test_slower_in_every_round_fails_but_two_of_three_does_not(self):
        same = [{"a": 100, "b": 100}] * 3
        g = decide(same, same, [{"a": 120, "b": 120}, {"a": 120, "b": 120}, {"a": 120, "b": 100}])
        self.assertEqual(g["verdict"], "fail")
        self.assertEqual((self.status(g, "a"), self.status(g, "b")), ("regression", "ok"))

    def test_known_slowdown_is_accepted_only_up_to_its_limit_and_for_its_version(self):
        same = [{"a": 100}] * 3
        known = [{"match": "lola/a", "candidate": "v2", "max_change": 0.3, "reason": "known"}]
        verdict = lambda ns, version: decide(same, same, [{"a": ns}] * 3, accepted=known, candidate_version=version)["verdict"]
        self.assertEqual([verdict(120, "v2"), verdict(140, "v2"), verdict(120, "v3")], ["pass", "fail", "fail"])

    def test_noisy_control_blames_the_machine(self):
        g = decide([{"a": 100}] * 3, [{"a": 120}] * 3, [{"a": 120}] * 3)
        self.assertEqual((g["verdict"], self.status(g, "a")), ("undecided", "undecided"))

    def test_a_machine_that_scatters_wildly_cannot_pass_anything(self):
        same = [{"a": 100, "b": 100}] * 3
        wild = [{"a": 130, "b": 70}, {"a": 70, "b": 130}, {"a": 100, "b": 100}]
        self.assertEqual(decide(same, wild, same)["verdict"], "undecided")

    def test_small_slowdown_does_not_stop_a_change(self):
        same = [{"a": 100, "b": 100}] * 3
        g = decide(same, same, [{"a": 108, "b": 112}] * 3, min_change=0.1)
        self.assertEqual((self.status(g, "a"), self.status(g, "b")), ("ok", "regression"))

    def test_missing_benchmark_fails_and_zero_does_not(self):
        same = [{"a": 100, "z": 0}] * 3
        self.assertEqual(self.status(decide(same, same, [{"a": 100, "z": 0}] * 3), "z"), "ok")
        self.assertEqual(decide(same, same, [{"z": 0}] * 3)["verdict"], "fail")

    def test_command_line_exit_status(self):
        for ns, status in ((100, 0), (150, 1)):
            with tempfile.TemporaryDirectory() as d:
                for r in (1, 2, 3):
                    for v in ("reference", "control", "candidate"):
                        save_json(run({"a": ns if v == "candidate" else 100}), Path(d, f"r{r}", v, "normalized.json"))
                p = subprocess.run([sys.executable, str(HERE / "gate.py"), d], capture_output=True, text=True)
                self.assertEqual(p.returncode, status, p.stderr)
                self.assertTrue(Path(d, "gate.md").exists())


class Flamegraph(unittest.TestCase):
    PERF = ("bench 12 1.0: 1 cpu-clock:\n\t  55 ns::Leaf<int>::run(int)+0x5 (/bin/bench)\n\t  44 main+0x1 (/bin/bench)\n\n"
            "bench 12 1.1: 1 cpu-clock:\n\t  44 main+0x9 (/bin/bench)\n\n")

    def test_fold_and_own_time(self):
        stacks = flamegraph.fold(self.PERF.splitlines())
        self.assertEqual(dict(stacks), {("main", "Leaf::run"): 1, ("main",): 1})
        self.assertEqual(flamegraph.self_time(stacks)["main"], 1)
        self.assertIn("Leaf::run", flamegraph.to_svg(stacks, "t"))

    def test_shorten(self):
        self.assertEqual(flamegraph.shorten("<a::b::Pub<T> as a::Send>::send::h0123456789abcdef"), "Pub::send")
        self.assertEqual(flamegraph.shorten("void x::y::Z<int, W<2>>::f(int const&) const"), "Z::f")


class StoreAndDashboard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.tag = config.load()["reference"]["communication"]
        names = {"F/AllocateSend": 200, "F/AllocateOnly": 100}
        for target in ("t1", "qdc-board"):
            folder = self.dir / "results" / target / "100"
            for r in (1, 2, 3):
                for v in ("reference", "control", "candidate"):
                    n = {**names, "F/AllocateOnly": 150} if v == "candidate" else names
                    save_json(run(n, f"100-r{r}-{v}", target, self.tag), folder / f"r{r}" / v / "normalized.json")
            subprocess.run([sys.executable, str(HERE / "gate.py"), str(folder)], capture_output=True, check=False)
            (folder / "profile").mkdir()
            (folder / "profile" / "lola-reference.folded").write_text("main;</script>x 3\nmain 1\n")
        self.db = self.dir / "x.db"
        self.counts = store.build(self.db, self.dir / "results", self.dir / "none.jsonl")

    def test_store_keeps_everything_but_confidential_targets(self):
        self.assertEqual((self.counts["runs"], self.counts["gates"], self.counts["results"]), (9, 1, 18))
        db = store.connect(self.db)
        self.assertEqual([r[0] for r in db.execute("SELECT DISTINCT target FROM runs")], ["t1"])
        private = store.build(self.dir / "p.db", self.dir / "results", self.dir / "none.jsonl", private=True)
        self.assertEqual((private["runs"], private["gates"]), (18, 2))
        store.export_csv(self.db, self.dir / "csv")
        self.assertEqual(len((self.dir / "csv" / "results.csv").read_text().splitlines()), 19)

    def test_board_sessions_show_library_comparison_and_release_history(self):
        d = self.dir / "results" / "qdc-board"
        save_json(run({"LolaAllocateSendBenchmarkFixture/AllocateSend": 200}, "s-p1", "qdc-board", self.tag), d / "20261222-1" / "p1" / "normalized.json")
        for name, tags in (("20261222-1", {"v0.6.0": 300, "v0.7.0": 200, "v0.8.0": 260}), ("20261223-1", {"v0.7.0": 200, "v0.8.0": 260})):
            for tag, ns in tags.items():
                for r in (1, 2, 3):
                    save_json(run({"F/AllocateSend": ns}, f"{name}-{r}-{tag}", "qdc-board", tag), d / name / "versions" / f"r{r}" / tag / "normalized.json")
        store.build(self.db, self.dir / "results", self.dir / "none.jsonl", private=True)
        data = dashboard.collect(store.connect(self.db), config.load())
        board = next(t for t in data["targets"] if t["name"] == "qdc-board")
        self.assertTrue(data["private"])
        self.assertEqual([(r["communication"], r["median_ns"], r["step"]) for r in board["releases"]],
                         [("v0.6.0", 300, 0), ("v0.7.0", 200, 1), ("v0.8.0", 260, 1)])

    def test_dashboard_names_the_slow_benchmark_and_embeds_data_safely(self):
        data = dashboard.collect(store.connect(self.db), config.load())
        data["verdict"] = dict(zip(("state", "headline", "detail"), dashboard.verdict(data)))
        self.assertEqual(data["verdict"]["state"], "fail")
        self.assertIn("Allocate: +50 % on t1", data["verdict"]["detail"])
        page = dashboard.render(data)
        payload = re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S).group(1)
        self.assertEqual(json.loads(payload)["targets"][0]["profiles"]["lola-reference"]["samples"], 4)
        self.assertNotIn("__DATA__", page)
        self.assertNotRegex(page, r'(src|href)="https?://')
        self.assertIn("| regression | Allocate |", dashboard.markdown(data))


class LibraryGate(unittest.TestCase):
    """library_gate.sh without building anything: stand-ins for the benchmark program and the results."""
    A = "a" * 40

    def gate(self, slow, *stages, **env):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d, "pipeline")
            root.mkdir()
            for f in HERE.iterdir():
                if f.suffix in (".py", ".sh", ".toml"):       # copies: they look for results/ next to themselves
                    (root / f.name).write_bytes(f.read_bytes())
                elif f.name in ("baseline", "dashboard"):
                    (root / f.name).symlink_to(f)
            for target, factor in (("t1", 1), ("t2", slow)):
                for r in (1, 2, 3):
                    for v in ("reference", "control", "candidate"):
                        save_json(run({"F/AllocateOnly": 100 * (factor if v == "candidate" else 1)}, "9", target, self.A),
                                  root / "results" / target / "9" / f"r{r}" / v / "normalized.json")
                e = {**os.environ, "ONLY": "lola", "REF_COMM": self.A, "CAND_COMM": self.A + "+x"}
                subprocess.run([sys.executable, str(HERE / "gate.py"), str(root / "results" / target / "9")], env=e, capture_output=True)
            p = subprocess.run(["bash", str(root / "library_gate.sh"), "lola", self.A, self.A + "+x", *stages], capture_output=True, text=True,
                               env={**os.environ, "RUN_ID": "9", "TARGET_NAME": "t1", "BIN": f"{d}/bin", "WORK": f"{d}/work", **env})
            page = root / "results" / "t1" / "9" / "report" / "report.md"
            return p, page.read_text() if page.exists() else ""

    def test_one_slow_machine_is_enough_to_stop_the_change(self):
        self.assertEqual(self.gate(1, "gate")[0].returncode, 0)
        p, page = self.gate(1.4, "gate", "report")
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertIn("regression: lola/F/AllocateOnly +40.0 %", p.stdout)
        self.assertIn("# LoLa aaaaaaa+x: one benchmark slower than LoLa aaaaaaa", page)

    def test_a_change_that_is_slow_on_purpose_has_to_be_noticed(self):
        self.assertEqual(self.gate(1.4, "gate", EXPECT="fail")[0].returncode, 0)
        self.assertEqual(self.gate(1, "gate", EXPECT="fail")[0].returncode, 1)

    def test_a_failed_stage_stops_the_ones_after_it(self):
        p, _ = self.gate(1, "integration", "gate", DURATION="1")       # nothing was built
        self.assertNotEqual(p.returncode, 0)
        self.assertRegex(p.stdout, r"gate +not run")


if __name__ == "__main__":
    unittest.main()
