"""Self-test for version_trend.py (several versions, interleaved rounds)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from benchlib import make_result, make_run  # noqa: E402
from version_trend import to_markdown, trend  # noqa: E402


def rounds(name, values):
    return [make_run([make_result("lola", name, {}, samples=[v, v * 1.01, v * 0.99])], host={}) for v in values]


class VersionTrendTests(unittest.TestCase):
    def test_small_steps_add_up(self):
        versions = [("v1", rounds("Send", [100.0, 100.0])), ("v2", rounds("Send", [104.0, 104.0])),
                    ("v3", rounds("Send", [108.0, 108.0]))]
        item = trend(versions, {})["lola/Send"]
        self.assertEqual(item["steps"]["v2"]["verdict"], "same")
        self.assertEqual(item["overall"]["verdict"], "slower in all pairs")
        md = to_markdown(versions, {"lola/Send": item})
        self.assertIn("| v1 | 100.0 |  |  |", md)
        self.assertIn("v1 to v3: +8.0 %, slower", md)

    def test_missing_round_is_refused(self):
        with self.assertRaises(ValueError):
            trend([("v1", rounds("Send", [1.0])), ("v2", rounds("Send", [1.0, 1.0]))], {})


if __name__ == "__main__":
    unittest.main()
