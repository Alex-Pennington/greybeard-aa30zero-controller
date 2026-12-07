"""T11 - late old-session records rejected; no automatic retry (AA-09, AA-12, AA-19)."""
import unittest

from support import configured, frx_writes


class T11(unittest.TestCase):
    def test_late_records_after_cancel_never_join_next_sweep(self):
        sup, dev, tr, clock = configured(points=10)
        sup.measure()
        while len(sup.tx.assembler.records) < 2:
            sup.poll()
        old_id = sup.tx.sweep_id
        sup.cancel()
        sup.acknowledge()
        self.assertEqual(sup.state, "DISARMED")
        # Old sweep keeps emitting; reconfigure immediately: the silent window
        # sees the old records and rejects the transaction.
        sup.configure(1_000_000, 200_000, 10, 50.0)
        sup.run_until_idle()
        self.assertEqual(sup.state, "FAULT")
        self.assertEqual(sup.fault_reason, "REPLAY")
        self.assertEqual(len(frx_writes(tr)), 1)
        self.assertEqual(sup.last_result.sweep_id, old_id)

    def test_late_bytes_before_measure_are_replay(self):
        sup, dev, tr, clock = configured()
        tr.inject_at(clock.now(), b"0.900000,50.000000,0.000000\r\n")
        r = sup.measure()
        self.assertTrue(r["ok"])
        sup.run_until_idle()
        self.assertEqual(sup.state, "FAULT")
        self.assertEqual(sup.fault_reason, "REPLAY")
        self.assertEqual(frx_writes(tr), [])
        self.assertEqual(sup.last_result.status, "NOT_RUN")
        self.assertEqual(sup.last_result.records, [])

    def test_idle_unsolicited_bytes_latch_fault_and_are_discarded(self):
        sup, dev, tr, clock = configured()
        tr.inject_at(clock.now(), b"1.000000,50.000000,0.000000\r\n")
        sup.poll()
        self.assertEqual(sup.state, "FAULT")
        self.assertGreater(sup.unsolicited_bytes, 0)

    def test_no_retry_after_timeout_or_fault(self):
        sup, dev, tr, clock = configured(frx_hook=lambda ls: ls[:1])
        sup.measure()
        sup.run_until_idle()
        self.assertEqual(sup.state, "FAULT")
        for _ in range(3000):
            sup.poll()
        self.assertEqual(len(frx_writes(tr)), 1)
        self.assertEqual(sup.measure()["reason"], "FAULT_LATCHED")
        sup.acknowledge()
        self.assertEqual(sup.state, "DISARMED")
        self.assertEqual(sup.measure()["reason"], "BAD_STATE")
        self.assertEqual(len(frx_writes(tr)), 1)

    def test_new_sweep_clears_old_result(self):
        sup, dev, tr, clock = configured()
        sup.measure()
        sup.run_until_idle()
        first = sup.last_result
        sup.configure(1_000_000, 200_000, 2, 50.0)
        sup.run_until_idle()
        sup.measure()
        self.assertIsNone(sup.last_result)
        sup.run_until_idle()
        self.assertIsNot(sup.last_result, first)
        self.assertNotEqual(sup.last_result.sweep_id, first.sweep_id)
        self.assertEqual(len(sup.last_result.records), 3)


if __name__ == "__main__":
    unittest.main()
