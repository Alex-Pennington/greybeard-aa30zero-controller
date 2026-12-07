"""T08 - N and N+1 fixture profiles, correct endpoints (AA-11, AA-12)."""
import unittest

from support import BENCH_FW150, SIM_N, SIM_N_PLUS_1, one_sweep


class T08(unittest.TestCase):
    def freqs(self, res):
        return [r.frequency_hz for r in res.records]

    def test_n_plus_1_frx2(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 200_000, 2)
        self.assertEqual(res.status, "COMPLETE", res.detail)
        self.assertEqual(self.freqs(res), [900_000, 1_000_000, 1_100_000])
        self.assertEqual(res.expected_count, 3)

    def test_native_protocol_synthetic_example(self):
        # NATIVE_PROTOCOL.md:14 synthetic example, N+1 profile.
        lines = ["0.900000,50.0,0.0", "1.000000,75.0,-10.0", "1.100000,25.0,10.0"]
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 200_000, 2, frx_hook=lambda ls: lines)
        self.assertEqual(res.status, "COMPLETE", res.detail)
        self.assertEqual([r.raw_line for r in res.records], lines)

    def test_n_frx2_two_endpoints(self):
        res, dev, tr = one_sweep(SIM_N, 1_000_000, 200_000, 2)
        self.assertEqual(res.status, "COMPLETE", res.detail)
        self.assertEqual(self.freqs(res), [900_000, 1_100_000])

    def test_frx10_manufacturer_example(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 14_500_000, 1_000_000, 10)
        self.assertEqual(res.status, "COMPLETE", res.detail)
        self.assertEqual(len(res.records), 11)
        self.assertEqual(self.freqs(res)[0], 14_000_000)
        self.assertEqual(self.freqs(res)[-1], 15_000_000)
        res, dev, tr = one_sweep(SIM_N, 14_500_000, 1_000_000, 10)
        self.assertEqual(len(res.records), 10)
        self.assertEqual((self.freqs(res)[0], self.freqs(res)[-1]), (14_000_000, 15_000_000))

    def test_non_integer_step_within_tolerance(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 100_000, 3)
        self.assertEqual(res.status, "COMPLETE", res.detail)
        self.assertEqual(self.freqs(res), [950_000, 983_333, 1_016_667, 1_050_000])

    def test_bench_profile_needs_trailing_ok(self):
        res, dev, tr = one_sweep(BENCH_FW150, 14_500_000, 1_000_000, 2)
        self.assertEqual(res.status, "COMPLETE", res.detail)
        self.assertEqual(self.freqs(res), [14_000_000, 14_500_000, 15_000_000])
        self.assertEqual(tr.writes, [b"ver\r\n", b"fq14500000\r\n", b"sw1000000\r\n", b"frx2\r\n"])


if __name__ == "__main__":
    unittest.main()
