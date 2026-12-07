"""Synthetic replay of the B03 bench records (BENCH_RECORD.md:176-181) and the
SWR regression: 58.825234 - j1.480794 against 50 ohm gives SWR about 1.18."""
import math
import unittest

from support import BENCH_FW150, FakeClock, MockTransport
from greybeard_aa30zero.analyzer import B03_RECORDS, B03_REQUEST, b03_replay_analyzer
from greybeard_aa30zero.metrics import compute
from greybeard_aa30zero.request import validate_request
from greybeard_aa30zero.serial_adapter import execute_sweep


class B03Replay(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.tr = MockTransport(self.clock, b03_replay_analyzer())
        req = validate_request(B03_REQUEST["center_hz"], B03_REQUEST["span_hz"],
                               B03_REQUEST["points_arg"], 50.0, BENCH_FW150)
        self.res = execute_sweep(self.tr, self.clock, BENCH_FW150, req, simulated=True,
                                 sweep_id="b03-replay")

    def test_replay_complete_n_plus_1_with_ok(self):
        self.assertEqual(self.res.status, "COMPLETE", self.res.detail)
        self.assertEqual([r.raw_line for r in self.res.records], list(B03_RECORDS))
        self.assertEqual([r.frequency_hz for r in self.res.records],
                         [14_000_000, 14_500_000, 15_000_000])
        self.assertEqual(self.tr.writes,
                         [b"ver\r\n", b"fq14500000\r\n", b"sw1000000\r\n", b"frx2\r\n"])
        self.assertEqual(self.res.ver_reply, "AA-30 ZERO 150")
        rx = b"".join(bytes.fromhex(e["hex"]) for e in self.tr.trace if e["dir"] == "rx")
        self.assertTrue(rx.endswith(b"15.000000,58.842029,-1.621352\r\nOK\r\n"))

    def test_swr_regression(self):
        m = compute(self.res.records[0].resistance, self.res.records[0].reactance, 50.0)
        self.assertAlmostEqual(m["swr"], 1.18, places=2)
        # independent closed form
        r, x, z0 = 58.825234, -1.480794, 50.0
        g = math.hypot(r - z0, x) / math.hypot(r + z0, x)
        self.assertAlmostEqual(m["swr"], (1 + g) / (1 - g), places=12)
        self.assertAlmostEqual(m["swr"], 1.179175, places=6)
        self.assertEqual(m["validity"], "VALID")

    def test_all_three_records_near_1_18(self):
        for rec in self.res.records:
            self.assertAlmostEqual(compute(rec.resistance, rec.reactance, 50.0)["swr"], 1.18,
                                   places=2)


if __name__ == "__main__":
    unittest.main()
