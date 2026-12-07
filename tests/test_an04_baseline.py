"""AN04 - U05 baseline save and point-by-point comparison."""
import json
import math
import unittest

from analysis_fixtures import run_cli, synth_doc, sweep_of, write
from support import local_tmpdir
from greybeard_aa30zero import baseline as bl, impedance as imp
from greybeard_aa30zero.sweepdata import AnalysisError, sweep_from_points


def resistor(r, center=7_100_000, span=200_000, points=4):
    return sweep_of(synth_doc("rlc", center, span, points, r_ohm=r, l_henry=0.0, c_farad=0.0),
                    f"r{r}")


def g(s):
    return [imp.gamma_from_z(z, 50.0) for z in s.z]


class AN04(unittest.TestCase):
    def roundtrip(self, s):
        return bl.load(json.loads(json.dumps(bl.make(s, label="lead A", created_utc="t"))))

    def test_save_and_load_preserve_records(self):
        s = resistor(50.0)
        doc = bl.make(s, label="lead A", created_utc="t")
        self.assertEqual(doc["records"], list(s.raw_lines))
        self.assertEqual(doc["source"]["sha256"], s.provenance["sha256"])
        b = self.roundtrip(s)
        self.assertEqual((b.freqs_hz, b.z), (s.freqs_hz, s.z))

    def test_identical_is_within_tolerance(self):
        s = resistor(50.0)
        b = self.roundtrip(s)
        out = bl.compare(b, g(b), s, g(s), 50.0, tol_gamma=0.0)
        self.assertEqual(out["summary"]["verdict"], "WITHIN_TOLERANCE")
        self.assertEqual(out["summary"]["max_d_gamma"], 0.0)

    def test_analytic_deltas(self):
        b = self.roundtrip(resistor(50.0))
        n = resistor(100.0)
        out = bl.compare(b, g(b), n, g(n), 50.0, tol_gamma=0.1, tol_r=10.0, tol_swr=0.5,
                         tol_x=1.0)
        p = out["points"][0]
        self.assertAlmostEqual(p["d_gamma"], 1 / 3, places=12)
        self.assertAlmostEqual(p["d_r_ohm"], 50.0, places=9)
        self.assertAlmostEqual(p["d_swr"], 1.0, places=9)
        self.assertIsNone(p["d_return_loss_db"])            # base RL is infinite
        self.assertEqual(p["flags"], ["D_GAMMA", "D_R", "D_SWR"])
        self.assertEqual(out["summary"]["flagged_points"], 5)
        self.assertEqual(out["summary"]["verdict"], "CHANGED")

    def test_small_change_below_tolerance(self):
        b = self.roundtrip(resistor(50.0))
        n = resistor(51.0)
        out = bl.compare(b, g(b), n, g(n), 50.0, tol_gamma=0.02)
        self.assertAlmostEqual(out["points"][0]["d_gamma"], 1 / 101, places=12)
        self.assertEqual(out["summary"]["verdict"], "WITHIN_TOLERANCE")

    def test_refusals(self):
        b = self.roundtrip(resistor(50.0))
        other = resistor(50.0, center=7_200_000)
        with self.assertRaises(AnalysisError) as cm:
            bl.compare(b, g(b), other, g(other), 50.0, tol_gamma=0.1)
        self.assertEqual(cm.exception.reason, "FREQUENCY_MISMATCH")
        with self.assertRaises(AnalysisError):
            bl.compare(b, g(b), b, g(b), 50.0, tol_gamma=None)
        with self.assertRaises(AnalysisError):
            bl.compare(b, g(b), b, g(b), 50.0, tol_gamma=-1)
        real = sweep_from_points([(f, z.real, z.imag) for f, z in zip(b.freqs_hz, b.z)],
                                 {"simulated": False, "profile_id": "synthetic"})
        with self.assertRaises(AnalysisError) as cm:
            bl.compare(b, g(b), real, g(real), 50.0, tol_gamma=0.1)
        self.assertEqual(cm.exception.reason, "MIXED_PROVENANCE")
        with self.assertRaises(AnalysisError):
            bl.load({"schema": bl.SCHEMA, "records": []})
        with self.assertRaises(AnalysisError):
            bl.load({"schema": bl.SCHEMA, "records": ["7.1,abc,0"]})
        with self.assertRaises(AnalysisError):
            bl.make(resistor(50.0), label="")

    def test_cli_save_then_compare(self):
        with local_tmpdir() as t:
            a = write(t, "a.json", synth_doc("rlc", 7_100_000, 200_000, 4, r_ohm=50.0,
                                             l_henry=0.0, c_farad=0.0))
            b = write(t, "b.json", synth_doc("rlc", 7_100_000, 200_000, 4, r_ohm=100.0,
                                             l_henry=0.0, c_farad=0.0))
            code, base = run_cli(["analyze", "baseline-save", "--input", a, "--label", "x"])
            self.assertEqual((code, base["schema"]), (0, bl.SCHEMA))
            bp = write(t, "base.json", base)
            code, out = run_cli(["analyze", "baseline-compare", "--baseline", bp, "--input", b,
                                 "--tol-gamma", "0.05"])
        self.assertEqual(code, 0)
        self.assertEqual(out["result"]["summary"]["verdict"], "CHANGED")
        self.assertTrue(math.isclose(out["result"]["points"][2]["d_swr"], 1.0))


if __name__ == "__main__":
    unittest.main()
