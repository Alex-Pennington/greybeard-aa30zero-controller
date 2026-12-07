"""T07 - malformed/extra fields, NaN/inf, negative R, excessive X/frequency (AA-10)."""
import unittest
from decimal import Decimal

import support  # noqa: F401
from greybeard_aa30zero.records import RecordError, parse_record


class T07(unittest.TestCase):
    def test_valid_preserves_raw(self):
        r = parse_record("14.000000,58.825234,-1.480794")
        self.assertEqual(r.frequency_hz, 14_000_000)
        self.assertEqual(r.raw_frequency_mhz, "14.000000")
        self.assertEqual(r.raw_resistance, "58.825234")
        self.assertEqual(r.raw_reactance, "-1.480794")
        self.assertEqual(r.reactance, Decimal("-1.480794"))
        self.assertEqual(r.raw_line, "14.000000,58.825234,-1.480794")

    def test_limits_inclusive(self):
        self.assertEqual(parse_record("0.060000,0,-10000").frequency_hz, 60_000)
        self.assertEqual(parse_record("30.000000,10000,10000").frequency_hz, 30_000_000)
        self.assertEqual(parse_record("1,50,0").frequency_hz, 1_000_000)

    def test_rejected(self):
        bad = [
            "", "14.0,50", "14.0,50,0,1", "14.0,50,0,", ",50,0",
            "14.0;50;0", "14,0,50,0", " 14.0,50,0", "14.0 ,50,0", "+14.0,50,0",
            "14.0,+50,0", "1e1,50,0", "14.0,5e1,0", "nan,50,0", "14.0,NaN,0",
            "14.0,inf,0", "14.0,50,-Infinity", "0x10,50,0", "14.0,50,0x1",
            "14.0,-0.000001,0", "14.0,-50,0", "14.0,10000.000001,0",
            "14.0,50,10000.5", "14.0,50,-10001", "0.059999,50,0",
            "30.000001,50,0", "99.0,50,0", "14.0000001,50,0", "-14.0,50,0",
            "14.,50,0", ".5,50,0", "14.0,50.,0", "1" * 20 + ",50,0",
        ]
        for line in bad:
            with self.assertRaises(RecordError, msg=line) as cm:
                parse_record(line)
            self.assertEqual(cm.exception.reason, "BAD_RECORD")


if __name__ == "__main__":
    unittest.main()
