"""T03 - center/span bounds, overflow, negative and odd spans (AA-05, AA-06)."""
import unittest

from support import SIM_N, SIM_N_PLUS_1
from greybeard_aa30zero.request import RequestError, validate_request


def bad(test, *args, reason="BAD_RANGE", profile=SIM_N_PLUS_1):
    with test.assertRaises(RequestError) as cm:
        validate_request(*args, profile)
    test.assertEqual(cm.exception.reason, reason)


class T03(unittest.TestCase):
    def test_valid_and_inclusive_limits(self):
        r = validate_request(14_500_000, 1_000_000, 2, 50, SIM_N_PLUS_1)
        self.assertEqual((r.start_hz, r.end_hz), (14_000_000, 15_000_000))
        r = validate_request(15_030_000, 29_940_000, 10, 50, SIM_N_PLUS_1)
        self.assertEqual((r.start_hz, r.end_hz), (60_000, 30_000_000))
        self.assertEqual(r.commands(), (b"fq15030000\r\n", b"sw29940000\r\n", b"frx10\r\n"))

    def test_endpoints_outside(self):
        bad(self, 15_030_000, 29_940_002, 10, 50)          # both ends out by 1 Hz
        bad(self, 60_000, 2, 1, 50)                          # start 59,999
        bad(self, 30_000_000, 2, 1, 50)                      # end 30,000,001
        bad(self, 59_999, 0, 1, 50)

    def test_negative_zero_odd(self):
        bad(self, -1_000_000, 1000, 2, 50)
        bad(self, 1_000_000, -1000, 2, 50)
        bad(self, 1_000_000, 0, 2, 50)
        bad(self, 1_000_000, 1001, 2, 50)                    # half-Hz endpoints

    def test_overflow_and_types(self):
        bad(self, 10 ** 30, 1000, 2, 50)
        bad(self, 1_000_000, 10 ** 30, 2, 50)
        bad(self, 1_000_000.0, 1000, 2, 50)
        bad(self, True, 1000, 2, 50)
        bad(self, "1000000", 1000, 2, 50)
        bad(self, 1_000_000, 1000, 2.0, 50)

    def test_points_bounds(self):
        bad(self, 1_000_000, 1000, 0, 50)
        bad(self, 1_000_000, 1000, -1, 50)
        bad(self, 1_000_000, 1000, 1, 50, profile=SIM_N)    # N profile needs 2 endpoints
        validate_request(1_000_000, 1000, 1000, 50, SIM_N_PLUS_1)   # 1001 points = bound
        bad(self, 1_000_000, 1000, 1001, 50)                 # 1002 points
        bad(self, 1_000_000, 1000, 10 ** 20, 50)


if __name__ == "__main__":
    unittest.main()
