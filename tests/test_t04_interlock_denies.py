"""T04 - invalid or absent route/inhibit/RF evidence denies sweep (AA-07, AA-08)."""
import unittest

from support import configured, frx_writes
from greybeard_aa30zero.safety import MockSafety, Observation


class T04(unittest.TestCase):
    def check(self, safety, reason):
        sup, dev, tr, clock = configured(safety=safety)
        r = sup.measure()
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], reason)
        self.assertFalse(sup.measurement_permission())
        self.assertEqual(frx_writes(tr), [])
        self.assertNotIn(b"fq1000000\r\n", tr.writes)

    def test_absent(self):
        self.check(MockSafety(Observation()), "INTERLOCK_OPEN")

    def test_invalid(self):
        self.check(MockSafety(Observation("ISOLATED", "ASSERTED", "ABSENT", 0.0, valid=False)),
                   "INTERLOCK_OPEN")

    def test_stale(self):
        self.check(MockSafety(Observation("ISOLATED", "ASSERTED", "ABSENT", -10.0), live=False),
                   "INTERLOCK_OPEN")   # older than the 2 s max age

    def test_inhibit_released(self):
        self.check(MockSafety(Observation("ISOLATED", "RELEASED", "ABSENT", 0.0)), "INTERLOCK_OPEN")

    def test_route_unknown_or_station(self):
        self.check(MockSafety(Observation("UNKNOWN", "ASSERTED", "ABSENT", 0.0)), "ROUTE_UNKNOWN")
        self.check(MockSafety(Observation("STATION", "ASSERTED", "ABSENT", 0.0)), "ROUTE_UNKNOWN")

    def test_external_rf(self):
        self.check(MockSafety(Observation("ISOLATED", "ASSERTED", "PRESENT", 0.0)), "RF_UNKNOWN")
        self.check(MockSafety(Observation("ISOLATED", "ASSERTED", "UNKNOWN", 0.0)), "RF_UNKNOWN")

    def test_future_timestamp_is_invalid(self):
        self.check(MockSafety(Observation("ISOLATED", "ASSERTED", "ABSENT", 1e9), live=False),
                   "INTERLOCK_OPEN")


if __name__ == "__main__":
    unittest.main()
