"""T09 - unknown profile, extra/missing/duplicate/out-of-order points (AA-11, AA-12)."""
import unittest

from support import BENCH_FW150, SIM_N, SIM_N_PLUS_1, one_sweep
from greybeard_aa30zero.profiles import UNKNOWN
from greybeard_aa30zero.transaction import FULL_STEPS, Transaction


class T09(unittest.TestCase):
    def run_hook(self, profile, hook):
        return one_sweep(profile, 1_000_000, 200_000, 2, frx_hook=hook)[0]

    def test_unknown_profile_cannot_transact(self):
        with self.assertRaises(ValueError):
            Transaction(transport=None, clock=None, profile=UNKNOWN, steps=FULL_STEPS)

    def test_extra_point(self):
        res = self.run_hook(SIM_N_PLUS_1, lambda ls: ls + ["1.200000,50.0,0.0"])
        self.assertEqual((res.status, res.reason), ("INVALID", "COUNT_MISMATCH"))
        self.assertEqual(len(res.records), 3)

    def test_extra_point_n_profile_is_n_plus_1_device(self):
        # an N+1 device under an N profile must not be accepted
        res, dev, tr = one_sweep(SIM_N, 1_000_000, 200_000, 2, count_mode="N+1")
        self.assertEqual(res.status, "INVALID")

    def test_missing_point(self):
        res = self.run_hook(SIM_N_PLUS_1, lambda ls: [ls[0], ls[2]])
        self.assertEqual((res.status, res.reason), ("INVALID", "BAD_RECORD"))
        self.assertEqual(len(res.records), 1)

    def test_missing_last_point_times_out_partial(self):
        res = self.run_hook(SIM_N_PLUS_1, lambda ls: ls[:2])
        self.assertEqual((res.status, res.reason), ("PARTIAL", "TIMEOUT"))
        self.assertTrue(res.quarantined)

    def test_duplicate_point(self):
        res = self.run_hook(SIM_N_PLUS_1, lambda ls: [ls[0], ls[0], ls[1], ls[2]])
        self.assertEqual((res.status, res.reason), ("INVALID", "BAD_RECORD"))
        self.assertIn("duplicate", res.detail)

    def test_out_of_order(self):
        res = self.run_hook(SIM_N_PLUS_1, lambda ls: [ls[1], ls[0], ls[2]])
        self.assertEqual(res.status, "INVALID")

    def test_ok_too_early_and_line_after_ok(self):
        res = self.run_hook(BENCH_FW150, lambda ls: [ls[0], "OK"])
        self.assertEqual((res.status, res.reason), ("INVALID", "COUNT_MISMATCH"))
        res = self.run_hook(BENCH_FW150, lambda ls: ls + ["0.900000,50.0,0.0"])
        self.assertEqual((res.status, res.reason), ("INVALID", "BAD_RECORD"))

    def test_bench_profile_without_ok_is_incomplete(self):
        res = self.run_hook(BENCH_FW150, lambda ls: [x for x in ls if x != "OK"])
        self.assertEqual((res.status, res.reason), ("PARTIAL", "TIMEOUT"))
        self.assertEqual(len(res.records), 3)

    def test_ok_on_count_profile_rejected(self):
        res = self.run_hook(SIM_N_PLUS_1, lambda ls: ls + ["OK"])
        self.assertEqual(res.status, "INVALID")

    def test_late_extra_after_count_caught_in_quiet_window(self):
        late = [(0.08, b"0.900000,50.000000,0.000000\r\n"),
                (0.13, b"1.000000,50.000000,0.000000\r\n"),
                (0.18, b"1.100000,50.000000,0.000000\r\n"),
                (0.40, b"1.200000,50.000000,0.000000\r\n")]
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 200_000, 2, reply_override={"frx": late})
        self.assertEqual((res.status, res.reason), ("INVALID", "COUNT_MISMATCH"))


if __name__ == "__main__":
    unittest.main()
