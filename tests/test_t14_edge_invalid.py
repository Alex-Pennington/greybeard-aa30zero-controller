"""T14 - zero resistance, open limit, invalid Z and reference, no clipping (AA-15)."""
import math
import unittest

import support  # noqa: F401
from greybeard_aa30zero.metrics import compute
from greybeard_aa30zero.request import RequestError, validate_reference


class T14(unittest.TestCase):
    def test_pure_reactance_gamma_one(self):
        for x in (0, 10, -10, 10000):
            m = compute(0, x, 50)
            self.assertEqual(m["gamma_mag"], 1.0, x)
            self.assertIsNone(m["swr"])
            self.assertEqual(m["swr_status"], "INFINITE")
            self.assertEqual(m["return_loss_db"], 0.0)
            self.assertIn("SWR_BEYOND_SPECIFIED_RANGE", m["flags"])

    def test_open_limit_not_clipped(self):
        m = compute(10000, 0, 50)
        self.assertAlmostEqual(m["swr"], 200.0, places=9)
        self.assertIn("SWR_BEYOND_SPECIFIED_RANGE", m["flags"])
        self.assertEqual(m["validity"], "FLAGGED")
        m = compute(5000, 0, 50)
        self.assertAlmostEqual(m["swr"], 100.0, places=9)

    def test_passivity_violation_flagged_not_clamped(self):
        m = compute(-10, 0, 50)
        self.assertGreater(m["gamma_mag"], 1.0)
        self.assertIsNone(m["swr"])
        self.assertEqual(m["swr_status"], "UNDEFINED")
        self.assertLess(m["return_loss_db"], 0)
        self.assertEqual(m["validity"], "INVALID")
        self.assertIn("PASSIVITY_VIOLATION", m["flags"])

    def test_gamma_undefined(self):
        m = compute(-50, 0, 50)
        self.assertIsNone(m["gamma_mag"])
        self.assertEqual(m["validity"], "INVALID")

    def test_invalid_impedance(self):
        for r, x in ((math.nan, 0), (50, math.inf), (-math.inf, 0), ("x", 0), (None, 0)):
            m = compute(r, x, 50)
            self.assertEqual(m["validity"], "INVALID", (r, x))
            self.assertIsNone(m["swr"])

    def test_invalid_reference(self):
        for z0 in (0, -50, math.nan, math.inf, True, "50", None):
            with self.assertRaises(RequestError, msg=repr(z0)):
                validate_reference(z0)
            m = compute(50, 0, z0)
            self.assertEqual(m["validity"], "INVALID")
            self.assertIsNone(m["swr"])

    def test_undocumented_reference_labelled(self):
        m = compute(60, 0, 60)
        self.assertIn("REFERENCE_NOT_DOCUMENTED", m["flags"])
        self.assertEqual(m["swr"], 1.0)


if __name__ == "__main__":
    unittest.main()
