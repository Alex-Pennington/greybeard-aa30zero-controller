"""T13 - 100-ohm resistive vs 50 ohm SWR 2; reactive analytic reference (AA-15)."""
import math
import unittest

import support  # noqa: F401
from greybeard_aa30zero.metrics import compute


class T13(unittest.TestCase):
    def test_100_vs_50(self):
        m = compute(100, 0, 50)
        self.assertAlmostEqual(m["gamma_mag"], 1 / 3, places=12)
        self.assertAlmostEqual(m["swr"], 2.0, places=12)
        self.assertAlmostEqual(m["return_loss_db"], 20 * math.log10(3), places=12)
        self.assertAlmostEqual(m["z_mag_ohm"], 100.0)
        self.assertAlmostEqual(m["phase_deg"], 0.0)

    def test_25_vs_50(self):
        m = compute(25, 0, 50)
        self.assertAlmostEqual(m["swr"], 2.0, places=12)
        self.assertAlmostEqual(m["gamma_re"], -1 / 3, places=12)

    def test_reactive_50_j50(self):
        m = compute(50, 50, 50)
        # Gamma = j50/(100+j50) = (0.2, 0.4); |G| = 1/sqrt(5); SWR = (3+sqrt5)/2
        self.assertAlmostEqual(m["gamma_re"], 0.2, places=12)
        self.assertAlmostEqual(m["gamma_im"], 0.4, places=12)
        self.assertAlmostEqual(m["gamma_mag"], 1 / math.sqrt(5), places=12)
        self.assertAlmostEqual(m["swr"], (3 + math.sqrt(5)) / 2, places=12)
        self.assertAlmostEqual(m["phase_deg"], 45.0, places=12)
        self.assertAlmostEqual(m["z_mag_ohm"], 50 * math.sqrt(2), places=12)

    def test_capacitive_sign_preserved(self):
        m = compute(50, -50, 50)
        self.assertAlmostEqual(m["gamma_im"], -0.4, places=12)
        self.assertAlmostEqual(m["phase_deg"], -45.0, places=12)


if __name__ == "__main__":
    unittest.main()
