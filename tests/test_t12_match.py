"""T12 - 50-ohm perfect match: SWR 1, infinite return loss explicit (AA-15)."""
import json
import unittest

import support  # noqa: F401
from greybeard_aa30zero.export import dumps
from greybeard_aa30zero.metrics import compute


class T12(unittest.TestCase):
    def test_perfect_match(self):
        m = compute(50, 0, 50)
        self.assertEqual(m["gamma_mag"], 0.0)
        self.assertEqual(m["swr"], 1.0)
        self.assertEqual(m["swr_status"], "OK")
        self.assertIsNone(m["return_loss_db"])
        self.assertEqual(m["return_loss_status"], "INFINITE")
        self.assertEqual(m["validity"], "VALID")
        s = dumps(m)
        self.assertNotIn("Infinity", s)
        self.assertNotIn("NaN", s)
        json.loads(s)

    def test_other_references_match(self):
        for z0 in (25, 75, 100):
            m = compute(z0, 0, z0)
            self.assertEqual((m["swr"], m["return_loss_status"]), (1.0, "INFINITE"))


if __name__ == "__main__":
    unittest.main()
