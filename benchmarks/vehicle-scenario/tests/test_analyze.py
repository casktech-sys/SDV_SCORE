import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import analyze  # noqa: E402

SEC = 1_000_000_000


def write(path, records):
    data = b"".join(struct.pack("=4Q", seq + 1, *rest) for seq, *rest in records)
    path.write_bytes(data + bytes(64))  # unused records at the end


class AnalyzeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        # start at 100 s, 10 s run: samples sent from 102 s to 109.5 s count
        self.times = [(i, 100 * SEC + i * SEC) for i in range(10)]

    def run_case(self, case, events="start 100000000000\n"):
        (self.dir / "events.txt").write_text(events)
        return analyze.analyze_run(self.dir, case, 10)

    def test_latency_loss_and_damage(self):
        write(self.dir / "pub_camera.0.rec", [(s, t, t + 50, 0) for s, t in self.times])
        write(self.dir / "sub_display.0.camera.rec",
              [(s, t, t + 1000 * s, int(s == 5)) for s, t in self.times if s != 4])
        t = self.run_case("idle")["topics"]["camera"]
        self.assertEqual((t["sent"], t["expected"], t["lost"], t["damaged"]), (8, 8, 1, 1))
        self.assertEqual(sorted(t["latency_ns"]), [2000, 3000, 5000, 6000, 7000, 8000, 9000])

    def test_failed_loan_is_not_a_loss_but_failed_wakeup_counts_as_sent(self):
        write(self.dir / "pub_radar.0.rec",
              [(s, t, t, {5: 1, 6: 3}.get(s, 0)) for s, t in self.times])
        write(self.dir / "sub_recorder.0.radar.rec", [(s, t, t + 1, 0) for s, t in self.times if s != 5])
        t = self.run_case("idle")["topics"]["radar"]
        self.assertEqual((t["sent"], t["not_sent"], t["lost"]), (7, 1, 0))

    def test_slow_recorder_is_left_out(self):
        write(self.dir / "pub_radar.0.rec", [(s, t, t, 0) for s, t in self.times])
        write(self.dir / "sub_recorder.0.radar.rec", [])
        write(self.dir / "sub_perception.0.radar.rec", [(s, t, t + 1, 0) for s, t in self.times])
        t = self.run_case("slow_sub")["topics"]["radar"]
        self.assertEqual((t["expected"], t["lost"]), (8, 0))

    def test_recovery_after_publisher_restart(self):
        write(self.dir / "pub_radar.0.rec", [])
        restarted = 1 << 32
        write(self.dir / "sub_perception.0.radar.rec", [(1, 1, 2, 0), (restarted, 106 * SEC, 106 * SEC + 5_000_000, 0)])
        write(self.dir / "sub_recorder.0.radar.rec", [(1, 1, 2, 0)])
        run = self.run_case("crash_pub", f"start {100 * SEC}\nkill {103 * SEC}\nrestart {106 * SEC}\n")
        self.assertEqual(run["recovery_ms"], {"perception": 5.0, "recorder": None})

    def test_percentile(self):
        self.assertEqual(analyze.percentile(list(range(1, 101)), 99), 99)
        self.assertEqual(analyze.percentile([7], 50), 7)
        self.assertIsNone(analyze.percentile([], 50))


if __name__ == "__main__":
    unittest.main()
