"""T10 - timeout/cancel/disconnect preserve the partial set only (AA-13, AA-14)."""
import unittest

from support import configured, one_sweep, writes_after_frx, SIM_N_PLUS_1


class T10(unittest.TestCase):
    def test_timeout_partial(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 200_000, 10, frx_hook=lambda ls: ls[:4])
        self.assertEqual((res.status, res.reason), ("PARTIAL", "TIMEOUT"))
        self.assertEqual(len(res.records), 4)
        self.assertEqual(res.expected_count, 11)
        self.assertTrue(res.quarantined)
        self.assertTrue(res.frx_sent)
        self.assertEqual(writes_after_frx(tr), [])

    def test_hard_deadline(self):
        # records keep coming slower than the inter-record deadline allows in total
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 200_000, 100, record_interval_s=4.0)
        self.assertEqual((res.status, res.reason), ("PARTIAL", "TIMEOUT"))
        self.assertIn("transaction deadline", res.detail)
        self.assertLess(len(res.records), 101)

    def test_cancel_partial(self):
        sup, dev, tr, clock = configured(points=10)
        sup.measure()
        while len(sup.tx.assembler.records) < 3:
            sup.poll()
        r = sup.cancel()
        self.assertTrue(r["ok"])
        self.assertIn("RF state UNKNOWN", r["data"]["notice"])
        self.assertEqual(sup.state, "STOPPING")
        res = sup.last_result
        self.assertEqual((res.status, res.reason), ("PARTIAL", "CANCELLED"))
        self.assertEqual(len(res.records), 3)
        self.assertEqual(writes_after_frx(tr), [])   # no guessed stop command

    def test_disconnect_partial(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 200_000, 10, disconnect_at=0.75)
        self.assertEqual((res.status, res.reason), ("PARTIAL", "SESSION_LOST"))
        self.assertGreater(len(res.records), 0)
        self.assertLess(len(res.records), 11)

    def test_no_synthetic_fill(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 200_000, 4, frx_hook=lambda ls: ls[:2])
        got = [r.raw_line for r in res.records]
        self.assertEqual(got, dev.sweep_lines(4)[:2])


if __name__ == "__main__":
    unittest.main()
