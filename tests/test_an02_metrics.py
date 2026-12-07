"""AN02 - U01/U03 per-point quantities against analytic loads; minimum SWR,
resonance and SWR bandwidth; the loader's strictness (sweepdata)."""
import json
import math
import os
import unittest

from analysis_fixtures import run_cli, synth_doc, sweep_of, write
from support import local_tmpdir
from greybeard_aa30zero import impedance as imp, synth
from greybeard_aa30zero.analyzer import B03_RECORDS
from greybeard_aa30zero.sweepdata import AnalysisError, parse_sweep_bytes, sweep_from_points

F = 10_000_000
W = 2 * math.pi * F


class AN02Point(unittest.TestCase):
    def test_100_ohm(self):
        p = imp.point(F, 50.0, z=100 + 0j)
        self.assertAlmostEqual(p["gamma_re"], 1 / 3, places=14)
        self.assertAlmostEqual(p["swr"], 2.0, places=12)
        self.assertAlmostEqual(p["return_loss_db"], 20 * math.log10(3), places=12)
        self.assertEqual(p["series_equivalent"]["kind"], "R")
        self.assertEqual(p["parallel"]["xp_status"], "INFINITE")
        self.assertAlmostEqual(p["parallel"]["rp_ohm"], 100.0, places=12)
        self.assertEqual((p["r_norm"], p["x_norm"]), (2.0, 0.0))

    def test_25_ohm(self):
        p = imp.point(F, 50.0, z=25 + 0j)
        self.assertAlmostEqual(p["gamma_re"], -1 / 3, places=14)
        self.assertAlmostEqual(p["swr"], 2.0, places=12)

    def test_50_plus_j50(self):
        p = imp.point(F, 50.0, z=50 + 50j)
        g = 50j / (100 + 50j)
        self.assertAlmostEqual(p["gamma_re"], g.real, places=14)
        self.assertAlmostEqual(p["gamma_im"], g.imag, places=14)
        gm = 1 / math.sqrt(5)
        self.assertAlmostEqual(p["swr"], (1 + gm) / (1 - gm), places=12)
        self.assertAlmostEqual(p["parallel"]["rp_ohm"], 100.0, places=12)
        self.assertAlmostEqual(p["parallel"]["xp_ohm"], 100.0, places=12)
        self.assertEqual(p["series_equivalent"]["kind"], "L")
        self.assertAlmostEqual(p["series_equivalent"]["henry"], 50 / W, places=18)
        self.assertAlmostEqual(p["parallel_equivalent"]["henry"], 100 / W, places=18)
        self.assertAlmostEqual(p["z_mag_ohm"], 50 * math.sqrt(2), places=12)
        self.assertAlmostEqual(p["phase_deg"], 45.0, places=12)

    def test_capacitive(self):
        p = imp.point(F, 50.0, z=10 - 50j)
        self.assertEqual(p["series_equivalent"]["kind"], "C")
        self.assertAlmostEqual(p["series_equivalent"]["farad"], 1 / (W * 50), places=20)
        xp = (100 + 2500) / -50
        self.assertAlmostEqual(p["parallel_equivalent"]["farad"], -1 / (W * xp), places=20)

    def test_match_and_open_and_beyond(self):
        p = imp.point(F, 50.0, z=50 + 0j)
        self.assertEqual((p["swr"], p["return_loss_db"], p["return_loss_status"]),
                         (1.0, None, "INFINITE"))
        p = imp.point(F, 50.0, gamma=1 + 0j)
        self.assertEqual((p["z_status"], p["r_ohm"], p["swr"], p["swr_status"]),
                         ("INFINITE", None, None, "INFINITE"))
        p = imp.point(F, 50.0, gamma=-1.1 + 0j)
        self.assertEqual(p["validity"], "INVALID")
        self.assertIsNone(p["swr"])
        self.assertLess(p["r_ohm"], 0)
        p = imp.point(F, 50.0, z=0 + 0j)
        self.assertEqual(p["parallel"]["rp_status"], "INFINITE")
        json.dumps(p, allow_nan=False)

    def test_reference_75(self):
        p = imp.point(F, 75.0, z=75 + 0j)
        self.assertEqual(p["swr"], 1.0)
        self.assertIn("REFERENCE_NOT_DOCUMENTED", imp.point(F, 60.0, z=60 + 0j)["flags"])

    def test_b03_regression(self):
        p = imp.point(14_000_000, 50.0, z=complex(58.825234, -1.480794))
        self.assertAlmostEqual(p["swr"], 1.179175, places=6)   # VERIFICATION A03


class AN02Summary(unittest.TestCase):
    R, L, C = 50.0, 1e-6, 100e-12          # f0 = 1/(2 pi sqrt(LC)) = 15.915 MHz

    def rlc(self, points=200):
        # 11-21 MHz: below about 11 MHz the RLC leaves the published X range, and the
        # strict parser refuses the record rather than clamping it
        return sweep_of(synth_doc("rlc", 16_000_000, 10_000_000, points, r_ohm=self.R,
                                  l_henry=self.L, c_farad=self.C))

    def test_series_resonance(self):
        s = self.rlc()
        out = imp.analyze(list(s.freqs_hz), 50.0, zs=list(s.z))
        f0 = 1 / (2 * math.pi * math.sqrt(self.L * self.C))
        res = out["summary"]["resonances"]
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["direction"], "RISING")
        self.assertLess(abs(res[0]["frequency_hz"] - f0), 1e3)     # step is 50 kHz
        self.assertAlmostEqual(res[0]["r_ohm"], 50.0, places=5)
        m = out["summary"]["min_swr"]
        self.assertLess(abs(m["frequency_hz"] - f0), 50e3)
        self.assertEqual(m["method"], "sampled")

    def test_bandwidth_against_analytic_edges(self):
        s = self.rlc(points=500)
        out = imp.analyze(list(s.freqs_hz), 50.0, zs=list(s.z), swr_threshold=2.0)
        runs = out["summary"]["swr_bandwidth"]["runs"]
        self.assertEqual(len(runs), 1)
        # SWR 2 with R = Z0 = 50: |X| / |100 + jX| = 1/3  ->  X = +-sqrt(1250)
        xe = math.sqrt(1250.0)

        def edge(x):
            a = self.L
            b = -x
            c = -1 / self.C
            w = (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)
            return w / (2 * math.pi)
        lo, hi = edge(-xe), edge(xe)
        self.assertLess(abs(runs[0]["low"]["frequency_hz"] - lo), 1e3)     # step 20 kHz
        self.assertLess(abs(runs[0]["high"]["frequency_hz"] - hi), 1e3)
        self.assertEqual(runs[0]["low"]["status"], "INTERPOLATED")
        self.assertFalse(runs[0]["width_is_lower_bound"])
        self.assertLessEqual(runs[0]["sampled_low_hz"], runs[0]["sampled_high_hz"])
        self.assertGreaterEqual(runs[0]["sampled_low_hz"], runs[0]["low"]["frequency_hz"])

    def test_bandwidth_at_sweep_edge_is_lower_bound(self):
        r = imp.swr_bandwidth([1, 2, 3, 4], [1.5, 1.6, 3.0, 1.2], 2.0)["runs"]
        self.assertEqual(len(r), 2)
        self.assertEqual(r[0]["low"]["status"], "AT_SWEEP_EDGE")
        self.assertTrue(r[0]["width_is_lower_bound"])
        self.assertAlmostEqual(r[0]["high"]["frequency_hz"], 2 + 0.4 / 1.4, places=12)
        self.assertEqual(r[1]["high"]["status"], "AT_SWEEP_EDGE")
        self.assertEqual(imp.swr_bandwidth([1, 2], [None, 3.0], 2.0)["runs"], [])
        with self.assertRaises(ValueError):
            imp.swr_bandwidth([1], [1.0], 0.5)

    def test_crossings_at_sample_and_undefined(self):
        r = imp.resonances([1, 2, 3, 4, 5], [-1.0, 0.0, 1.0, None, -1.0])
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["frequency_hz"], r[0]["direction"]), (2.0, "RISING"))
        r = imp.resonances([10, 20], [2.0, -2.0])
        self.assertEqual((r[0]["frequency_hz"], r[0]["direction"]), (15.0, "FALLING"))

    def test_min_swr_none_when_all_undefined(self):
        self.assertIsNone(imp.min_swr([imp.point(1, 50.0, gamma=1 + 0j)]))


class AN02Loader(unittest.TestCase):
    def kiosk(self):
        code, d = run_cli(["sweep", "--simulate", "--center-hz", "14500000", "--span-hz",
                           "1000000", "--points", "2", "--load", "b03-replay", "--csv"])
        self.assertEqual(code, 0)
        return d

    def test_b03_replay_json_and_csv_agree(self):
        d = self.kiosk()
        sj = parse_sweep_bytes(json.dumps(d).encode(), "j")
        sc = parse_sweep_bytes(d["csv"].encode(), "c")
        self.assertEqual(sj.freqs_hz, sc.freqs_hz)
        self.assertEqual(sj.z, sc.z)
        self.assertEqual(list(sj.raw_lines), list(B03_RECORDS))
        self.assertTrue(sj.simulated and sc.simulated)
        self.assertEqual(sj.provenance["profile_id"], "aa30zero-fw150-bench")

    def test_cli_metrics_on_b03(self):
        with local_tmpdir() as t:
            p = write(t, "b03.json", self.kiosk())
            code, out = run_cli(["analyze", "metrics", "--input", p])
        self.assertEqual(code, 0)
        self.assertEqual(out["status"], "OK")
        self.assertEqual(out["calibration"]["status"], "UNCALIBRATED")
        self.assertFalse(out["frx_sent"])
        self.assertFalse(out["transmitter_permission"])
        self.assertAlmostEqual(out["result"]["points"][0]["swr"], 1.179175, places=6)
        self.assertEqual(out["result"]["points"][0]["r_ohm"], 58.825234)
        self.assertEqual(out["result"]["summary"]["min_swr"]["frequency_hz"], 14_000_000)

    def test_refusals(self):
        d = self.kiosk()
        cases = {}
        x = json.loads(json.dumps(d)); x["status"] = "PARTIAL"; cases["INPUT_NOT_COMPLETE"] = x
        x = json.loads(json.dumps(d)); x["validity"]["quarantined"] = True
        cases["INPUT_NOT_COMPLETE "] = x
        x = json.loads(json.dumps(d)); x["records"][1]["record"]["frequency_hz"] = 1
        cases["BAD_RECORD"] = x
        x = json.loads(json.dumps(d)); x["records"][1]["record"]["raw_line"] = "14.5,nan,0"
        cases["BAD_RECORD "] = x
        x = json.loads(json.dumps(d)); x["records"] = []; cases["EMPTY_INPUT"] = x
        x = json.loads(json.dumps(d)); x["schema"] = "other"; cases["BAD_INPUT"] = x
        x = json.loads(json.dumps(d)); x["records"].reverse(); cases["BAD_INPUT "] = x
        for reason, doc in cases.items():
            with self.assertRaises(AnalysisError, msg=reason) as cm:
                parse_sweep_bytes(json.dumps(doc).encode())
            self.assertEqual(cm.exception.reason, reason.strip())
        with self.assertRaises(AnalysisError):
            parse_sweep_bytes(b'{"schema": NaN}')
        with self.assertRaises(AnalysisError):
            parse_sweep_bytes(d["csv"].replace("COMPLETE", "PARTIAL").encode())
        with self.assertRaises(AnalysisError):
            parse_sweep_bytes(b"\xff\xfe")
        with self.assertRaises(AnalysisError):
            sweep_from_points([])
        with self.assertRaises(AnalysisError):
            sweep_from_points([(1, float("inf"), 0)])
        with self.assertRaises(AnalysisError):
            sweep_from_points([(k + 1, 1.0, 0.0) for k in range(1002)])

    def test_cli_refusal_exit_and_shape(self):
        with local_tmpdir() as t:
            code, out = run_cli(["analyze", "metrics", "--input", os.path.join(t, "absent")])
        self.assertEqual(code, 1)
        self.assertEqual((out["status"], out["reason"]), ("REFUSED", "BAD_INPUT"))
        self.assertIsNone(out["result"])


if __name__ == "__main__":
    unittest.main()
