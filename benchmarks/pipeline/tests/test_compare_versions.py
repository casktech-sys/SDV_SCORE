"""Self-test for compare_versions.py (interleaved A/B pairs)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from benchlib import make_result, make_run  # noqa: E402
from compare_versions import compare_pairs, to_markdown  # noqa: E402


def run(vals):
    return make_run([make_result("lola", name, {}, samples=[v, v * 1.01, v * 0.99]) for name, v in vals.items()],
                    host={})


class CompareVersionsTests(unittest.TestCase):
    def test_verdicts(self):
        a = {"Slow": 100.0, "Fast": 100.0, "Same": 100.0, "Mixed": 100.0}
        pairs = [
            (run(a), run({"Slow": 120.0, "Fast": 80.0, "Same": 101.0, "Mixed": 120.0})),
            (run(a), run({"Slow": 125.0, "Fast": 85.0, "Same": 99.0, "Mixed": 100.0})),
            (run(a), run({"Slow": 115.0, "Fast": 82.0, "Same": 102.0, "Mixed": 80.0})),
        ]
        rep = compare_pairs(pairs)
        v = {r["id"]: r for r in rep["rows"]}
        self.assertEqual(v["lola/Slow"]["verdict"], "slower in all pairs")
        self.assertAlmostEqual(v["lola/Slow"]["change_median"], 0.20)
        self.assertAlmostEqual(v["lola/Slow"]["change_min"], 0.15)
        self.assertEqual(v["lola/Fast"]["verdict"], "faster in all pairs")
        self.assertEqual(v["lola/Same"]["verdict"], "same")
        self.assertEqual(v["lola/Mixed"]["verdict"], "mixed")
        self.assertIn("slower in all pairs", to_markdown(rep, "1.0", "main"))


if __name__ == "__main__":
    unittest.main()
