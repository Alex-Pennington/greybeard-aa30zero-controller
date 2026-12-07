"""AN05 - U06/U08/U09 against synthetic lossy lines of known length, VF, loss and Z0."""
import math
import unittest

from analysis_fixtures import line, run_cli, synth_doc, write
from support import local_tmpdir
from greybeard_aa30zero import cable, impedance as imp
from greybeard_aa30zero.sweepdata import AnalysisError

C0 = 299_792_458.0


def xr(s, z0=50.0):
    pts = [imp.point(f, z0, z=z) for f, z in zip(s.freqs_hz, s.z)]
    return [p["x_ohm"] for p in pts], [p["r_ohm"] for p in pts]


class AN05Length(unittest.TestCase):
    def check(self, end, length=10.0, vf=0.66):
        s = line(end, length_m=length, vf=vf)
        x, r = xr(s)
        out = cable.resonance_length(list(s.freqs_hz), x, end, vf=vf, rs=r)
        df = vf * C0 / (2 * length)
        self.assertLess(abs(out["spacing_hz"] / df - 1), 2e-3)
        self.assertLess(abs(out["length_m"] - length), 0.02)
        self.assertEqual(out["flags"], [])
        out = cable.resonance_length(list(s.freqs_hz), x, end, length_m=length)
        self.assertLess(abs(out["velocity_factor"] - vf), 2e-3)
        return out

    def test_open_end_odd_quarter_waves(self):
        out = self.check("open")
        self.assertEqual([c["mode_quarter_waves"] for c in out["low_z_crossings"]], [1, 3, 5])
        self.assertEqual(len(out["high_z_crossings_hz"]), 3)     # half waves, not used

    def test_short_end_half_waves(self):
        out = self.check("short")
        self.assertEqual([c["mode_quarter_waves"] for c in out["low_z_crossings"]], [2, 4, 6])

    def test_other_lengths(self):
        for length, vf in ((25.0, 0.82), (6.0, 0.66)):
            self.check("open", length, vf)

    def test_single_crossing_assumed_fundamental(self):
        s = line("open", length_m=3.0, vf=0.66)            # quarter wave 16.5 MHz
        x, r = xr(s)
        out = cable.resonance_length(list(s.freqs_hz), x, "open", vf=0.66)
        self.assertIn("SINGLE_CROSSING_ASSUMED_FUNDAMENTAL", out["flags"])
        self.assertNotIn("FUNDAMENTAL_NOT_VERIFIED", out["flags"])
        self.assertLess(abs(out["length_m"] - 3.0), 0.01)
        s = line("open", length_m=3.0, vf=0.66, center=20_000_000, span=8_000_000)
        x, r = xr(s)
        out = cable.resonance_length(list(s.freqs_hz), x, "open", vf=0.66)
        self.assertIn("FUNDAMENTAL_NOT_VERIFIED", out["flags"])

    def test_no_crossing_refused(self):
        # quarter wave 49 MHz; 20-30 MHz, because at 60 kHz an open 1 m line reads
        # beyond the published +-10000 ohm X range and the parser refuses the record
        s = line("open", length_m=1.0, vf=0.66, center=25_000_000, span=10_000_000)
        x, r = xr(s)
        with self.assertRaises(AnalysisError) as cm:
            cable.resonance_length(list(s.freqs_hz), x, "open")
        self.assertEqual(cm.exception.reason, "NO_RESONANCE")

    def test_bad_arguments(self):
        for kw in ({"vf": 1.2}, {"vf": 0}, {"length_m": -1}, {"vf": 0.6, "length_m": 1}):
            with self.assertRaises(AnalysisError):
                cable.resonance_length([1, 2], [-1.0, 1.0], "open", **kw)
        with self.assertRaises(AnalysisError):
            cable.resonance_length([1, 2], [-1.0, 1.0], "middle")
        out = cable.resonance_length([1, 2], [-1.0, 1.0], "open", length_m=1e9)
        self.assertIn("IMPLAUSIBLE_VF", out["flags"])


class AN05Loss(unittest.TestCase):
    def test_one_way_loss_is_half_return_loss(self):
        for end in ("open", "short"):
            s = line(end, length_m=10.0, loss_db_per_m=0.03)
            g = [imp.gamma_from_z(z, 50.0) for z in s.z]
            out = cable.loss_from_return_loss(list(s.freqs_hz), g, length_m=10.0, z0=50.0)
            for p in out["points"]:
                self.assertAlmostEqual(p["one_way_loss_db"], 0.3, places=4)
                self.assertAlmostEqual(p["db_per_m"], 0.03, places=5)
            self.assertEqual(out["summary"]["non_positive_points"], 0)

    def test_mismatched_line_needs_line_ohm(self):
        s = line("open", z0_line=75.0, length_m=10.0, loss_db_per_m=0.03)
        g = [imp.gamma_from_z(z, 50.0) for z in s.z]
        wrong = cable.loss_from_return_loss(list(s.freqs_hz), g, z0=50.0)
        right = cable.loss_from_return_loss(list(s.freqs_hz), g, z0=50.0, line_ohm=75.0)
        for p in right["points"]:
            self.assertAlmostEqual(p["one_way_loss_db"], 0.3, places=4)
        self.assertGreater(max(abs(p["one_way_loss_db"] - 0.3) for p in wrong["points"]), 0.05)

    def test_gain_flagged_not_hidden(self):
        out = cable.loss_from_return_loss([1, 2], [1.05 + 0j, 0.9 + 0j], z0=50.0)
        self.assertEqual(out["points"][0]["status"], "NON_POSITIVE_LOSS")
        self.assertLess(out["points"][0]["one_way_loss_db"], 0)


class AN05Z0(unittest.TestCase):
    def test_open_short_recovers_z0_and_loss(self):
        for z0l in (50.0, 75.0, 93.0):
            o = line("open", z0_line=z0l, loss_db_per_m=0.03)
            s = line("short", z0_line=z0l, loss_db_per_m=0.03)
            out = cable.z0_open_short(list(o.freqs_hz), list(o.z), list(s.freqs_hz), list(s.z))
            self.assertAlmostEqual(out["summary"]["z0_re_ohm_median"], z0l, delta=0.01)
            self.assertAlmostEqual(out["summary"]["z0_im_ohm_median"], 0.0, delta=0.01)
            self.assertAlmostEqual(out["summary"]["one_way_loss_db_median"], 0.3, delta=1e-3)
            self.assertGreater(out["summary"]["points_used"], 10)

    def test_open_short_grid_mismatch(self):
        o = line("open")
        s = line("short", center=15_000_000, span=29_000_000)
        with self.assertRaises(AnalysisError):
            cable.z0_open_short(list(o.freqs_hz), list(o.z), list(s.freqs_hz), list(s.z))

    def test_resistor_method(self):
        s = line(50.0, z0_line=75.0, loss_db_per_m=0.0, points=500)
        x, r = xr(s)
        out = cable.z0_r_extremes(list(s.freqs_hz), r, x, 50.0)
        self.assertAlmostEqual(out["r_max"]["r_ohm"], 112.5, delta=0.1)
        self.assertAlmostEqual(out["r_min"]["r_ohm"], 50.0, delta=0.01)
        self.assertAlmostEqual(out["z0_ohm"], 75.0, delta=0.05)
        self.assertEqual(out["flags"], [])
        out = cable.z0_r_extremes(list(s.freqs_hz)[:5], r[:5], x[:5], 120.0)
        self.assertIn("EXTREMES_NOT_BRACKETED", out["flags"])
        self.assertIn("TERMINATION_OUTSIDE_50_100_OHM", out["flags"])

    def test_cli_cable_and_z0(self):
        kw = dict(z0_line=50.0, length_m=10.0, vf=0.66, loss_db_per_m=0.03)
        with local_tmpdir() as t:
            o = write(t, "o.json", synth_doc("line", 15_030_000, 29_940_000, 200,
                                             termination="open", **kw))
            sh = write(t, "s.json", synth_doc("line", 15_030_000, 29_940_000, 200,
                                              termination="short", **kw))
            code, out = run_cli(["analyze", "cable", "--input", o, "--end", "open",
                                 "--vf", "0.66"])
            self.assertEqual(code, 0)
            self.assertAlmostEqual(out["result"]["length"]["length_m"], 10.0, delta=0.02)
            self.assertAlmostEqual(out["result"]["loss"]["summary"]["first"]["db_per_m"], 0.03,
                                   delta=1e-4)
            code, out = run_cli(["analyze", "z0", "--open", o, "--short", sh])
            self.assertEqual(code, 0)
            self.assertAlmostEqual(out["result"]["summary"]["z0_re_ohm_median"], 50.0,
                                   delta=0.01)
            code, out = run_cli(["analyze", "z0", "--open", o])
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
