"""READY means "profile and safe fixture valid" (SPECIFICATION Model; AA-07,
AA-08, AA-19). Identification alone never reaches READY: with an unsafe or
unknown safety observation the supervisor stops in CONFIGURE, measure still
refuses with the safety reason, and nothing promotes it to READY on its own.
A safety loss while READY latches FAULT. DECISIONS "READY requires the safe
fixture" records the reading."""
import io
import json
import unittest

from support import configured, frx_writes, rig
from greybeard_aa30zero import cli
from greybeard_aa30zero.safety import MockSafety, Observation

UNSAFE = [
    (Observation(), "INTERLOCK_OPEN"),
    (Observation("ISOLATED", "ASSERTED", "ABSENT", 0.0, valid=False), "INTERLOCK_OPEN"),
    (Observation("ISOLATED", "RELEASED", "ABSENT", 0.0), "INTERLOCK_OPEN"),
    (Observation("STATION", "ASSERTED", "ABSENT", 0.0), "ROUTE_UNKNOWN"),
    (Observation("ISOLATED", "ASSERTED", "PRESENT", 0.0), "RF_UNKNOWN"),
]


def _sup_after_configure(obs, live=True):
    sup, dev, tr, clock = rig(safety=MockSafety(obs, live=live))
    r = sup.configure(1_000_000, 200_000, 2, 50.0)
    assert r["ok"], r
    sup.run_until_idle()
    return sup, dev, tr, clock


class ReadyNeedsSafety(unittest.TestCase):
    def test_unsafe_identify_stops_in_configure(self):
        for obs, reason in UNSAFE:
            with self.subTest(obs=obs):
                sup, dev, tr, clock = _sup_after_configure(obs)
                self.assertEqual(sup.state, "CONFIGURE")
                self.assertNotIn("ready", [e for _, e, _ in sup.history])
                self.assertFalse(sup.measurement_permission())
                st = sup.status()
                self.assertEqual(st["state"], "CONFIGURE")
                self.assertFalse(st["data"]["measurement_permission"])
                r = sup.measure()
                self.assertEqual((r["ok"], r["reason"]), (False, reason))
                self.assertEqual(tr.writes, [b"ver\r\n"])
                self.assertEqual(dev.frx_count, 0)

    def test_safe_identify_reaches_ready(self):
        sup, dev, tr, clock = configured()
        self.assertEqual(sup.state, "READY")
        self.assertTrue(sup.measurement_permission())

    def test_no_automatic_promotion_when_safety_returns(self):
        sup, dev, tr, clock = _sup_after_configure(Observation())
        sup.safety.set(route="ISOLATED", inhibit="ASSERTED", external_rf="ABSENT")
        for _ in range(50):
            sup.poll()
        sup.status()
        self.assertEqual(sup.state, "CONFIGURE")
        r = sup.measure()
        self.assertEqual((r["ok"], r["reason"]), (False, "BAD_STATE"))
        self.assertEqual(frx_writes(tr), [])
        # an explicit configure re-identifies and, now safe, reaches READY
        self.assertTrue(sup.configure(1_000_000, 200_000, 2, 50.0)["ok"])
        sup.run_until_idle()
        self.assertEqual(sup.state, "READY")

    def test_safety_loss_while_ready_latches_fault(self):
        for event in ("status", "poll", "measure", "heartbeat"):
            with self.subTest(event=event):
                sup, dev, tr, clock = configured()
                self.assertEqual(sup.state, "READY")
                sup.safety.set(inhibit="RELEASED")
                getattr(sup, event)()
                self.assertEqual(sup.state, "FAULT")
                self.assertEqual(sup.fault_reason, "INTERLOCK_OPEN")
                sup.safety.set(inhibit="ASSERTED")
                sup.poll()
                self.assertEqual(sup.state, "FAULT")       # latched, no auto rearm
                self.assertEqual(sup.measure()["reason"], "FAULT_LATCHED")
                self.assertTrue(sup.acknowledge()["ok"])
                self.assertEqual(sup.state, "DISARMED")
                self.assertEqual(frx_writes(tr), [])

    def test_stale_observation_while_ready_latches_fault(self):
        sup, dev, tr, clock = configured(safety=MockSafety(
            Observation("ISOLATED", "ASSERTED", "ABSENT", 0.0), live=False))
        # identify finished inside the 2 s max age, so READY was reached
        self.assertEqual(sup.state, "READY")
        clock.advance(5.0)
        sup.status()
        self.assertEqual((sup.state, sup.fault_reason), ("FAULT", "INTERLOCK_OPEN"))


def _jsonl(scenario, *lines):
    out = io.StringIO()
    code = cli.main(["jsonl", "--scenario", scenario], stdin=io.StringIO("\n".join(lines) + "\n"),
                    stdout=out)
    return code, [json.loads(x) for x in out.getvalue().splitlines()]


CONFIGURE = ('{"v":1,"id":1,"op":"configure","boot_id":"sim-boot-1","center_hz":1000000,'
             '"span_hz":200000,"points_arg":2,"reference_ohm":50}')
STATUS = '{"v":1,"id":2,"op":"status"}'
MEASURE = '{"v":1,"id":3,"op":"measure","boot_id":"sim-boot-1"}'


class JsonlReady(unittest.TestCase):
    def test_unsafe_scenario_never_ready(self):
        code, rs = _jsonl("unsafe", CONFIGURE, STATUS, MEASURE)
        self.assertEqual(code, 0)
        self.assertEqual((rs[0]["ok"], rs[0]["state"], rs[0]["reason"]),
                         (False, "CONFIGURE", "INTERLOCK_OPEN"))
        self.assertEqual(rs[1]["state"], "CONFIGURE")
        self.assertFalse(rs[1]["data"]["measurement_permission"])
        self.assertEqual((rs[2]["ok"], rs[2]["reason"]), (False, "INTERLOCK_OPEN"))
        self.assertTrue(all(r["state"] != "READY" for r in rs))

    def test_safe_scenario_ready(self):
        code, rs = _jsonl("safe-bench", CONFIGURE, STATUS)
        self.assertEqual((rs[0]["ok"], rs[0]["state"], rs[0]["reason"]), (True, "READY", "OK"))
        self.assertTrue(rs[1]["data"]["measurement_permission"])


if __name__ == "__main__":
    unittest.main()
