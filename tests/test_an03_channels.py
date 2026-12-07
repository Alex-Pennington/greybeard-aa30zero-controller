"""AN03 - U02 channel planning (a record lands exactly on each channel; planning
output only, no approval flag) and per-channel evaluation by exact-Hz lookup."""
import unittest

from analysis_fixtures import run_cli, synth_doc, sweep_of
from greybeard_aa30zero import channels as ch, impedance as imp
from greybeard_aa30zero.profiles import BENCH_FW150
from greybeard_aa30zero.sweepdata import AnalysisError, provenance_summary


class AN03Plan(unittest.TestCase):
    def test_record_lands_on_each_channel(self):
        chans = [7_102_000, 3_596_000, 14_109_000]          # synthetic values only
        for n in (2, 4, 10):
            out = ch.plan(chans, 1_000_000, n)
            self.assertEqual([r["channel_hz"] for r in out["requests"]], sorted(chans))
            for r in out["requests"]:
                exp = BENCH_FW150.expected_frequencies(r["center_hz"] - r["span_hz"] // 2,
                                                       r["span_hz"], r["points_arg"])
                self.assertEqual([int(f) for f in exp], r["expected_frequencies_hz"])
                self.assertTrue(all(f.denominator == 1 for f in exp))
                self.assertEqual(r["expected_frequencies_hz"][r["channel_record_index"]],
                                 r["channel_hz"])

    def test_planning_only_no_approval_flag(self):
        out = ch.plan([7_102_000], 1_000_000, 2)
        args = out["requests"][0]["kiosk_arguments"]
        self.assertTrue(args.startswith("sweep --center-hz 7102000 --span-hz 1000000 --points 2"))
        self.assertNotIn("--standing", args)
        self.assertNotIn("--approval", args)
        self.assertNotIn("--port", args)
        self.assertIn("Nothing was swept", out["notice"])
        self.assertIn("Antenna use stays out", out["approval"])

    def test_bad_plans(self):
        for args in (([7_000_000], 1_000_000, 3), ([7_000_000], 1_000_000, 0),
                     ([7_000_000], 1_000_001, 2), ([7_000_000], 1_000_002, 4),
                     ([], 1_000_000, 2), ([7_000_000, 7_000_000], 1_000_000, 2),
                     ([0], 1_000_000, 2), ([7_000_000], 0, 2)):
            with self.assertRaises(AnalysisError, msg=str(args)):
                ch.plan(*args)

    def test_out_of_range_channel_listed_not_shifted(self):
        out = ch.plan([100_000, 7_000_000], 1_000_000, 2)
        self.assertEqual([r["channel_hz"] for r in out["requests"]], [7_000_000])
        self.assertEqual(out["refused"][0]["channel_hz"], 100_000)
        self.assertEqual(out["refused"][0]["reason"], "BAD_RANGE")

    def test_channel_text(self):
        self.assertEqual(ch.parse_channel_text("# list\n7102000\n\n3596000  # note\n"),
                         [3_596_000, 7_102_000])
        with self.assertRaises(AnalysisError):
            ch.parse_channel_text("7.102 MHz\n")
        with self.assertRaises(AnalysisError):
            ch.parse_channel_text("# nothing\n")


class AN03Evaluate(unittest.TestCase):
    def setUp(self):
        self.a = sweep_of(synth_doc("rlc", 7_102_000, 1_000_000, 2, r_ohm=100.0, l_henry=0.0,
                                    c_farad=0.0), "a")
        self.b = sweep_of(synth_doc("rlc", 3_596_000, 1_000_000, 2, r_ohm=50.0, l_henry=0.0,
                                    c_farad=0.0), "b")
        self.m = [(provenance_summary(s), list(s.freqs_hz),
                   [imp.gamma_from_z(z, 50.0) for z in s.z]) for s in (self.a, self.b)]

    def test_verdicts(self):
        out = ch.evaluate([7_102_000, 3_596_000, 10_000_000], self.m, 50.0, swr_limit=1.5)
        by = {c["channel_hz"]: c for c in out["channels"]}
        self.assertEqual(by[7_102_000]["status"], "FAIL")
        self.assertAlmostEqual(by[7_102_000]["measurements"][0]["swr"], 2.0, places=9)
        self.assertEqual(by[3_596_000]["status"], "PASS")
        self.assertEqual(by[10_000_000]["status"], "NOT_MEASURED")
        self.assertEqual(by[10_000_000]["measurements"], [])
        self.assertEqual(out["counts"], {"FAIL": 1, "PASS": 1, "NOT_MEASURED": 1})

    def test_exact_hz_only(self):
        out = ch.evaluate([7_102_001], self.m, 50.0, swr_limit=3.0)
        self.assertEqual(out["channels"][0]["status"], "NOT_MEASURED")

    def test_no_limit_no_verdict(self):
        out = ch.evaluate([7_102_000], self.m, 50.0)
        self.assertEqual(out["channels"][0]["status"], "MEASURED")
        self.assertIsNone(out["channels"][0]["measurements"][0]["verdict"])
        with self.assertRaises(AnalysisError):
            ch.evaluate([7_102_000], self.m, 50.0, swr_limit=0.9)

    def test_cli(self):
        code, out = run_cli(["analyze", "channels-plan", "--freq-hz", "7102000,14109000",
                             "--span-hz", "1000000", "--points", "2"])
        self.assertEqual(code, 0)
        self.assertEqual(len(out["result"]["requests"]), 2)
        code, out = run_cli(["analyze", "channels-plan", "--freq-hz", "7102000",
                             "--span-hz", "1000000", "--points", "3"])
        self.assertEqual((code, out["status"]), (1, "REFUSED"))


if __name__ == "__main__":
    unittest.main()
