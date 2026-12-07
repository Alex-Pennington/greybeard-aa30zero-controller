"""T17 - fault during sweep removes permission, keeps inhibit; no assumed RF off
(AA-08, AA-14, AA-20)."""
import unittest

from support import configured, writes_after_frx


class T17(unittest.TestCase):
    def run_fault(self, **change):
        sup, dev, tr, clock = configured(points=10)
        sup.measure()
        while len(sup.tx.assembler.records) < 2:
            sup.poll()
        sup.safety.schedule(clock.now(), **change)
        sup.poll()
        return sup, tr

    def check(self, sup, tr, reason):
        self.assertEqual(sup.state, "FAULT")
        self.assertEqual(sup.fault_reason, reason)
        st = sup.status()["data"]
        self.assertFalse(st["measurement_permission"])
        self.assertFalse(st["transmitter_permission"])
        self.assertEqual(st["rf_state"], "UNKNOWN")
        self.assertEqual(writes_after_frx(tr), [])        # no guessed stop command
        res = sup.last_result
        self.assertEqual(res.status, "PARTIAL")
        self.assertTrue(res.quarantined)
        self.assertEqual(len(res.records), 2)
        # latched: no automatic return, explicit acknowledge only to DISARMED
        for _ in range(1000):
            sup.poll()
        self.assertEqual(sup.state, "FAULT")
        self.assertEqual(sup.configure(1_000_000, 200_000, 2, 50.0)["reason"], "FAULT_LATCHED")
        sup.acknowledge()
        self.assertEqual(sup.state, "DISARMED")
        self.assertFalse(sup.measurement_permission())

    def test_inhibit_lost(self):
        self.check(*self.run_fault(inhibit="RELEASED"), "INTERLOCK_OPEN")

    def test_route_changes(self):
        self.check(*self.run_fault(route="STATION"), "ROUTE_UNKNOWN")

    def test_external_rf_appears(self):
        self.check(*self.run_fault(external_rf="PRESENT"), "RF_UNKNOWN")

    def test_observation_goes_stale(self):
        sup, dev, tr, clock = configured(points=10)
        sup.measure()
        while len(sup.tx.assembler.records) < 2:
            sup.poll()
        # last observation is 1.9 s old and stops updating; max age is 2 s
        sup.safety.set(live=False, observed_at=clock.now() - 1.9)
        while sup.state == "MEASURING":
            sup.poll()
        self.assertEqual(sup.fault_reason, "INTERLOCK_OPEN")
        self.assertEqual(writes_after_frx(tr), [])

    def test_heartbeat_loss_during_sweep(self):
        sup, dev, tr, clock = configured(points=10)
        self.assertTrue(sup.measure()["ok"])
        sup.heartbeat_timeout_s = 0.2      # the sweep takes longer than this
        sup.run_until_idle()
        self.assertEqual(sup.state, "FAULT")
        self.assertEqual(sup.fault_reason, "SESSION_LOST")
        self.assertEqual(writes_after_frx(tr), [])


if __name__ == "__main__":
    unittest.main()
