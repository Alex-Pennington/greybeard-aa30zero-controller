"""AN06 - U10 TDR: the pure-Python FFT, a synthetic cable of known length and VF
in bandpass and lowpass modes, the stated resolution and range, and refusals."""
import cmath
import math
import random
import unittest

from analysis_fixtures import line, run_cli, synth_doc, write
from support import local_tmpdir
from greybeard_aa30zero import impedance as imp, tdr
from greybeard_aa30zero.sweepdata import AnalysisError

C0 = 299_792_458.0


def gam(s, z0=50.0):
    return [imp.gamma_from_z(z, z0) for z in s.z]


def harmonic_line(termination, points=100, **kw):
    p = tdr.harmonic_plan(points)
    return line(termination, center=p["center_hz"], span=p["span_hz"], points=points, **kw)


class AN06FFT(unittest.TestCase):
    def test_matches_naive_dft(self):
        rng = random.Random(7)
        for n in (1, 2, 8, 64):
            a = [complex(rng.uniform(-1, 1), rng.uniform(-1, 1)) for _ in range(n)]
            for inv in (False, True):
                s = 1 if inv else -1
                ref = [sum(a[k] * cmath.exp(s * 2j * math.pi * k * m / n) for k in range(n))
                       for m in range(n)]
                got = tdr.fft(a, inverse=inv)
                self.assertLess(max(abs(x - y) for x, y in zip(got, ref)), 1e-9)
        with self.assertRaises(ValueError):
            tdr.fft([0j] * 6)

    def test_windows(self):
        for name in tdr.WINDOWS:
            w = tdr.window(name, 9, half=True)
            self.assertAlmostEqual(w[0], 1.0, places=12)
            self.assertTrue(all(a >= b - 1e-12 for a, b in zip(w, w[1:])))
            s = tdr.window(name, 8)
            self.assertTrue(all(abs(s[i] - s[-1 - i]) < 1e-12 for i in range(8)))
        with self.assertRaises(AnalysisError):
            tdr.window("kaiser", 4)


class AN06Bandpass(unittest.TestCase):
    def test_fault_at_known_distance(self):
        for length, vf in ((10.0, 0.66), (37.0, 0.82)):
            s = line("open", length_m=length, vf=vf)
            out = tdr.tdr(list(s.freqs_hz), gam(s), 50.0, vf=vf, include_trace=False)
            self.assertEqual(out["mode"], "bandpass")
            top = max(out["peaks"], key=lambda p: p["magnitude"])
            self.assertLess(abs(top["distance_m"] - length), 0.25)
            # matched lossy line: |G| = 10^(-2 * 0.03 dB/m * length / 20)
            self.assertAlmostEqual(top["magnitude"], 10 ** (-2 * 0.03 * length / 20), delta=0.02)

    def test_resolution_and_range_stated(self):
        s = line("open")
        out = tdr.tdr(list(s.freqs_hz), gam(s), 50.0, vf=0.66, include_trace=False)
        span = s.freqs_hz[-1] - s.freqs_hz[0]
        step = s.freqs_hz[1] - s.freqs_hz[0]
        self.assertAlmostEqual(out["resolution_m"], 0.66 * C0 / (2 * span), places=9)
        self.assertAlmostEqual(out["resolution_m"], 3.3, delta=0.01)     # survey U10 figure
        self.assertAlmostEqual(out["range_m"], 0.66 * C0 / (2 * step), places=6)
        self.assertEqual(out["resolution_label"], "low resolution: ~c*VF/(2*span)")
        self.assertEqual(out["resolution_window_factor"], 2.0)

    def test_without_vf_distances_are_electrical(self):
        s = line("open", length_m=10.0, vf=0.66)
        out = tdr.tdr(list(s.freqs_hz), gam(s), 50.0, include_trace=False)
        self.assertIn("VF_NOT_GIVEN_DISTANCES_ELECTRICAL", out["flags"])
        top = max(out["peaks"], key=lambda p: p["magnitude"])
        self.assertLess(abs(top["distance_m"] - 10.0 / 0.66), 0.4)

    def test_refusals(self):
        with self.assertRaises(AnalysisError) as cm:
            tdr.tdr([1_000_000 + 100_000 * k + (50_000 if k == 3 else 0) for k in range(8)],
                    [0j] * 8, 50.0)
        self.assertEqual(cm.exception.reason, "NONUNIFORM_GRID")
        with self.assertRaises(AnalysisError):
            tdr.tdr([1, 2, 3], [0j] * 3, 50.0)
        s = line("open")
        with self.assertRaises(AnalysisError) as cm:
            tdr.tdr(list(s.freqs_hz), gam(s), 50.0, mode="lowpass")
        self.assertEqual(cm.exception.reason, "NOT_HARMONIC_GRID")
        with self.assertRaises(AnalysisError):
            tdr.tdr(list(s.freqs_hz), gam(s), 50.0, vf=1.5)


class AN06Lowpass(unittest.TestCase):
    def step_at(self, out, d):
        t = out["trace"]
        i = min(range(len(t["distance_m"])), key=lambda k: abs(t["distance_m"][k] - d))
        return t["step"][i], t["impedance_ohm"][i]

    def test_open_and_short_sign_and_distance(self):
        for end, sign in (("open", 1), ("short", -1)):
            s = harmonic_line(end, length_m=10.0, vf=0.66, loss_db_per_m=0.03)
            out = tdr.tdr(list(s.freqs_hz), gam(s), 50.0, vf=0.66)
            self.assertEqual(out["mode"], "lowpass")
            self.assertIn("DC_EXTRAPOLATED", out["flags"])
            self.assertAlmostEqual(out["range_m"], 0.66 * C0 / (2 * out["step_hz"]) * 7 / 8,
                                   places=6)
            self.assertAlmostEqual(out["resolution_m"],
                                   0.66 * C0 / (2 * s.freqs_hz[-1]), places=9)
            self.assertAlmostEqual(out["dc_gamma"], sign * 10 ** (-0.6 / 20), delta=0.01)
            before, z_before = self.step_at(out, 4.0)
            after, _ = self.step_at(out, 20.0)
            self.assertLess(abs(before), 0.05)
            self.assertAlmostEqual(z_before, 50.0, delta=5.0)
            self.assertAlmostEqual(after, sign * 0.933, delta=0.03)
            top = max(out["peaks"], key=lambda p: p["magnitude"])
            self.assertLess(abs(top["distance_m"] - 10.0), 0.5)

    def test_impedance_profile_of_75_ohm_line(self):
        # 20 m of 75 ohm line ending in 50 ohm: profile about 75 ohm, then about 50
        s = harmonic_line(50.0, z0_line=75.0, length_m=20.0, vf=0.66, loss_db_per_m=0.0)
        out = tdr.tdr(list(s.freqs_hz), gam(s), 50.0, vf=0.66)
        _, z = self.step_at(out, 10.0)
        self.assertAlmostEqual(z, 75.0, delta=4.0)      # "a rough estimate" [19]
        _, z = self.step_at(out, 40.0)
        self.assertAlmostEqual(z, 50.0, delta=4.0)

    def test_harmonic_plan_is_valid_request(self):
        from greybeard_aa30zero.profiles import BENCH_FW150
        from greybeard_aa30zero.request import validate_request
        for n in (8, 50, 100, 400):
            p = tdr.harmonic_plan(n)
            validate_request(p["center_hz"], p["span_hz"], n, 50.0, BENCH_FW150)
            self.assertEqual(p["start_hz"], p["step_hz"])
            self.assertEqual(p["span_hz"] % n, 0)
            self.assertLessEqual(p["end_hz"], 30_000_000)
        with self.assertRaises(AnalysisError):
            tdr.harmonic_plan(4)
        with self.assertRaises(AnalysisError):     # step would fall below 60 kHz
            tdr.harmonic_plan(1000)

    def test_cli_tdr_and_calibrated(self):
        with local_tmpdir() as t:
            o = write(t, "o.json", synth_doc("line", 15_030_000, 29_940_000, 200, z0_line=50.0,
                                             length_m=10.0, vf=0.66, loss_db_per_m=0.03,
                                             termination="open"))
            code, out = run_cli(["analyze", "tdr", "--input", o, "--vf", "0.66", "--no-trace"])
        self.assertEqual(code, 0)
        self.assertNotIn("trace", out["result"])
        top = max(out["result"]["peaks"], key=lambda p: p["magnitude"])
        self.assertLess(abs(top["distance_m"] - 10.0), 0.25)


if __name__ == "__main__":
    unittest.main()
