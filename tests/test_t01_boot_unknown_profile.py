"""T01 - boot/reboot/disconnect, unknown profile: permission denied (AA-01-03)."""
import unittest

import support
from support import BOOT, configured, rig
from greybeard_aa30zero.jsonl import JsonLineServer
from greybeard_aa30zero.profiles import UNKNOWN


class T01(unittest.TestCase):
    def test_boot_is_disarmed_and_denied(self):
        sup, dev, tr, clock = rig()
        self.assertEqual(sup.state, "DISARMED")
        self.assertFalse(sup.measurement_permission())
        self.assertEqual(sup.measure()["reason"], "BAD_STATE")
        self.assertEqual(tr.writes, [])
        self.assertFalse(tr.is_open)       # boot opens nothing

    def test_reboot_invalidates_old_boot_id(self):
        sup, dev, tr, clock = configured()
        server = JsonLineServer(sup)
        # A new supervisor instance is a reboot: new boot id, DISARMED.
        sup2, _, _, _ = rig(boot_id="boot-B")
        server2 = JsonLineServer(sup2)
        r = server2.handle(b'{"v":1,"id":1,"op":"measure","boot_id":"%s"}' % BOOT.encode())
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "SESSION_LOST")
        self.assertEqual(sup2.state, "DISARMED")
        self.assertFalse(sup2.measurement_permission())

    def test_link_reset_denies(self):
        sup, dev, tr, clock = configured()
        self.assertTrue(sup.measurement_permission())
        sup.link_reset()
        self.assertEqual(sup.state, "DISARMED")
        self.assertFalse(sup.measurement_permission())
        self.assertEqual(sup.measure()["reason"], "BAD_STATE")

    def test_disconnect_while_ready_denies(self):
        sup, dev, tr, clock = configured()
        tr.disconnect_now()
        sup.poll()
        self.assertEqual(sup.state, "DISARMED")
        self.assertFalse(sup.measurement_permission())
        self.assertEqual(support.frx_writes(tr), [])

    def test_disconnect_during_identify_faults(self):
        sup, dev, tr, clock = rig(disconnect_at=0.2)
        self.assertTrue(sup.configure(1_000_000, 200_000, 2, 50.0)["ok"])
        sup.run_until_idle()
        self.assertEqual(sup.state, "FAULT")
        self.assertEqual(sup.fault_reason, "SESSION_LOST")
        self.assertFalse(sup.measurement_permission())

    def test_unknown_profile_denied(self):
        sup, dev, tr, clock = rig(UNKNOWN, ver="AA-30 ZERO 150")
        r = sup.configure(1_000_000, 200_000, 2, 50.0)
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "UNKNOWN_PROFILE")
        self.assertFalse(sup.measurement_permission())
        self.assertEqual(tr.writes, [])

    def test_wrong_firmware_string_is_unknown_profile(self):
        sup, dev, tr, clock = rig(ver="AA-30 ZERO 151")
        sup.configure(1_000_000, 200_000, 2, 50.0)
        sup.run_until_idle()
        self.assertEqual(sup.state, "FAULT")
        self.assertEqual(sup.fault_reason, "UNKNOWN_PROFILE")
        self.assertEqual(tr.writes, [b"ver\r\n"])


if __name__ == "__main__":
    unittest.main()
