"""AN01 - U04 one-port SOL calibration: recovery of injected error terms, exact
frequency matching, no extrapolation, singular refusal, provenance."""
import cmath
import json
import random
import unittest

from analysis_fixtures import synth_doc, sweep_of
from greybeard_aa30zero import calibration as cal, impedance as imp, synth
from greybeard_aa30zero.sweepdata import AnalysisError, sweep_from_points


def standards(points=50, center=15_030_000, span=29_940_000):
    return [sweep_of(synth_doc(k, center, span, points), k)
            for k in ("sol-open", "sol-short", "sol-load", "sol-dut")]


def sweep_from_gm(freqs, gms, z_ref=50.0, prov=None):
    pts = []
    for f, g in zip(freqs, gms):
        z = z_ref * (1 + g) / (1 - g)
        pts.append((f, z.real, z.imag))
    return sweep_from_points(pts, prov or {"profile_id": "p", "simulated": True})


class AN01Exact(unittest.TestCase):
    """Pure complex arithmetic, no record rounding."""

    def test_solve_recovers_random_terms(self):
        rng = random.Random(1207)
        for _ in range(200):
            e00 = complex(rng.uniform(-.2, .2), rng.uniform(-.2, .2))
            e11 = complex(rng.uniform(-.3, .3), rng.uniform(-.3, .3))
            t = cmath.rect(rng.uniform(.3, 1.2), rng.uniform(-3, 3))
            gl = complex(rng.uniform(-.2, .2), rng.uniform(-.2, .2))
            ga = (1 + 0j, -1 + 0j, gl)
            gm = [cal.forward(g, e00, e11, t) for g in ga]
            r = cal.solve_terms(gm, ga)
            for got, want in zip(r, (e00, e11, t)):
                self.assertAlmostEqual(abs(got - want), 0.0, places=11)
            dut = cmath.rect(rng.uniform(0, 1), rng.uniform(-3, 3))
            self.assertAlmostEqual(abs(cal.correct(cal.forward(dut, e00, e11, t), *r) - dut),
                                   0.0, places=11)

    def test_identity_terms(self):
        gm = [1 + 0j, -1 + 0j, 0j]
        e00, e11, t = cal.solve_terms(gm, gm)
        self.assertAlmostEqual(abs(e00), 0, places=15)
        self.assertAlmostEqual(abs(e11), 0, places=15)
        self.assertAlmostEqual(abs(t - 1), 0, places=15)

    def test_singular_refused(self):
        with self.assertRaises(AnalysisError) as cm:       # load measured as the open
            cal.solve_terms([0.9 + 0j, -0.9 + 0j, 0.9 + 0j], (1 + 0j, -1 + 0j, 0j))
        self.assertEqual(cm.exception.reason, "SINGULAR_CALIBRATION")
        with self.assertRaises(AnalysisError):              # load defined as the open
            cal.solve_terms([0.9 + 0j, -0.8 + 0j, 0.1 + 0j], (1 + 0j, -1 + 0j, 1 + 0j))

    def test_identical_readings_singular(self):
        # every standard reads the same (lead disconnected): the 3x3 system is singular
        g = 0.3 + 0.2j
        for gm in ([g, g, g], [g, g * (1 + 1e-13), g * (1 - 1e-13)]):
            with self.assertRaises(AnalysisError) as cm:
                cal.solve_terms(gm, (1 + 0j, -1 + 0j, 0j))
            self.assertEqual(cm.exception.reason, "SINGULAR_CALIBRATION")
            self.assertIn("do not determine", cm.exception.detail)

    def test_passive_out_of_circle_not_clamped(self):
        terms = (0j, 0j, 1 + 0j)
        self.assertAlmostEqual(abs(cal.correct(1.2 + 0j, *terms)), 1.2, places=12)
        p = imp.point(1_000_000, 50.0, gamma=cal.correct(1.2 + 0j, *terms))
        self.assertEqual(p["validity"], "INVALID")
        self.assertIn("PASSIVITY_VIOLATION", p["flags"])
        self.assertIsNone(p["swr"])


class AN01Records(unittest.TestCase):
    """Through firmware-formatted records (6 decimals) and the strict parser."""

    def setUp(self):
        self.o, self.s, self.l, self.d = standards()
        self.doc = cal.build(self.o, self.s, self.l, plane="end of test lead",
                             created_utc="2026-12-07T00:00:00+00:00")
        self.terms = cal.Terms(json.loads(json.dumps(self.doc)))

    def test_terms_recovered(self):
        for f, got in self.terms.by_hz.items():
            for g, w in zip(got, synth.error_terms(f)):
                self.assertLess(abs(g - w), 1e-6, f)

    def test_dut_recovered(self):
        g = cal.apply(self.terms, self.d)
        for f, ga in zip(self.d.freqs_hz, g):
            true = imp.gamma_from_z(synth.rlc_z(f, **synth.SOL_DUT), 50.0)
            self.assertLess(abs(ga - true), 1e-6, f)
        # the uncalibrated reading is far off: the correction is doing the work
        raw = imp.gamma_from_z(self.d.z[25], 50.0)
        true = imp.gamma_from_z(synth.rlc_z(self.d.freqs_hz[25], **synth.SOL_DUT), 50.0)
        self.assertGreater(abs(raw - true), 0.05)

    def test_load_standard_reads_ideal_after_cal(self):
        for ga in cal.apply(self.terms, self.l):
            self.assertLess(abs(ga), 1e-6)

    def test_raw_reference_does_not_matter(self):
        doc75 = cal.build(self.o, self.s, self.l, plane="p", raw_reference_ohm=75.0)
        t75 = cal.Terms(doc75)
        for a, b in zip(cal.apply(self.terms, self.d), cal.apply(t75, self.d)):
            self.assertLess(abs(a - b), 1e-9)

    def test_known_load_resistance(self):
        e = (0.02 + 0.01j, 0.05 - 0.02j, 0.9 * cmath.exp(-0.3j))
        freqs = [1_000_000 + 100_000 * k for k in range(5)]
        z0, rl = 50.0, 47.3
        gl = imp.gamma_from_z(complex(rl), z0)
        mk = lambda ga: sweep_from_gm(freqs, [cal.forward(ga, *e)] * 5)
        doc = cal.build(mk(1 + 0j), mk(-1 + 0j), mk(gl), plane="p", load_ohm=rl)
        self.assertEqual(doc["standards"]["load"]["resistance_ohm"], rl)
        t = cal.Terms(doc)
        dut = 0.3 - 0.4j
        for ga in cal.apply(t, mk(dut)):
            self.assertLess(abs(ga - dut), 1e-6)
        # the same data with the load assumed ideal is measurably wrong
        wrong = cal.Terms(cal.build(mk(1 + 0j), mk(-1 + 0j), mk(gl), plane="p"))
        self.assertGreater(abs(cal.apply(wrong, mk(dut))[0] - dut), 1e-3)

    def test_provenance_recorded(self):
        d = self.doc
        self.assertEqual(d["schema"], cal.SCHEMA)
        self.assertEqual(d["reference_plane"], "end of test lead")
        self.assertEqual(set(d["sources"]), {"open", "short", "load"})
        for role in ("open", "short", "load"):
            self.assertEqual(len(d["sources"][role]["sha256"]), 64)
            self.assertTrue(d["sources"][role]["simulated"])
        self.assertEqual(d["standards"]["open"]["model"], "ideal")
        self.assertEqual(d["frequencies_hz"], list(self.o.freqs_hz))
        self.assertTrue(d["simulated"])
        self.assertEqual(d["created_utc"], "2026-12-07T00:00:00+00:00")
        self.assertIn("Never extrapolated", d["limits"])

    def test_standard_grids_must_match(self):
        o2 = sweep_of(synth_doc("sol-open", 15_030_000, 29_940_000, 30))
        with self.assertRaises(AnalysisError) as cm:
            cal.build(o2, self.s, self.l, plane="p")
        self.assertEqual(cm.exception.reason, "FREQUENCY_MISMATCH")

    def test_uncovered_dut_refused_never_extrapolated(self):
        dut = sweep_of(synth_doc("sol-dut", 14_500_000, 1_000_000, 2))
        with self.assertRaises(AnalysisError) as cm:
            cal.apply(self.terms, dut)
        self.assertEqual(cm.exception.reason, "FREQUENCY_NOT_COVERED")

    def test_dut_off_grid_by_one_hz_refused(self):
        pts = [(f + 1, z.real, z.imag) for f, z in zip(self.d.freqs_hz, self.d.z)]
        dut = sweep_from_points(pts, dict(self.d.provenance))
        with self.assertRaises(AnalysisError) as cm:
            cal.apply(self.terms, dut)
        self.assertEqual(cm.exception.reason, "FREQUENCY_NOT_COVERED")

    def test_dut_subset_of_grid_accepted(self):
        idx = [0, 10, 25]
        pts = [(self.d.freqs_hz[i], self.d.z[i].real, self.d.z[i].imag) for i in idx]
        dut = sweep_from_points(pts, dict(self.d.provenance))
        self.assertEqual(len(cal.apply(self.terms, dut)), 3)

    def test_singular_sweeps_refused(self):
        with self.assertRaises(AnalysisError) as cm:
            cal.build(self.o, self.s, self.o, plane="p")
        self.assertEqual(cm.exception.reason, "SINGULAR_CALIBRATION")

    def test_plane_required(self):
        with self.assertRaises(AnalysisError):
            cal.build(self.o, self.s, self.l, plane="  ")

    def test_mixed_provenance_refused(self):
        real = sweep_from_points([(f, z.real, z.imag) for f, z in zip(self.l.freqs_hz,
                                                                         self.l.z)],
                                 {"simulated": False, "profile_id": "synthetic"})
        with self.assertRaises(AnalysisError) as cm:
            cal.build(self.o, self.s, real, plane="p")
        self.assertEqual(cm.exception.reason, "MIXED_PROVENANCE")
        with self.assertRaises(AnalysisError) as cm:
            cal.apply(self.terms, real)
        self.assertEqual(cm.exception.reason, "MIXED_PROVENANCE")
        other = sweep_from_points([(f, z.real, z.imag) for f, z in zip(self.d.freqs_hz,
                                                                          self.d.z)],
                                  {"simulated": True, "profile_id": "aa30zero-fw150-bench"})
        with self.assertRaises(AnalysisError):
            cal.apply(self.terms, other)

    def test_already_calibrated_input_refused(self):
        prov = dict(self.d.provenance, calibration="CALIBRATED")
        dut = sweep_from_points([(f, z.real, z.imag) for f, z in zip(self.d.freqs_hz,
                                                                        self.d.z)], prov)
        with self.assertRaises(AnalysisError):
            cal.apply(self.terms, dut)

    def test_bad_calibration_files_refused(self):
        bad = []
        d = json.loads(json.dumps(self.doc)); d["schema"] = "x"; bad.append(d)
        d = json.loads(json.dumps(self.doc)); d["terms"][3]["e00"] = [1.0]; bad.append(d)
        d = json.loads(json.dumps(self.doc)); d["terms"][3]["frequency_hz"] = 1; bad.append(d)
        d = json.loads(json.dumps(self.doc)); d["terms"][3]["e01e10"] = [0.0, 0.0]; bad.append(d)
        d = json.loads(json.dumps(self.doc)); d["frequencies_hz"] = d["frequencies_hz"][:-1]
        bad.append(d)
        d = json.loads(json.dumps(self.doc)); d["reference_plane"] = ""; bad.append(d)
        d = json.loads(json.dumps(self.doc)); d["terms"] = []; bad.append(d)
        for i, d in enumerate(bad):
            with self.assertRaises(AnalysisError, msg=str(i)):
                cal.Terms(d)


if __name__ == "__main__":
    unittest.main()
