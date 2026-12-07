"""T02 - identification never generates FRX or an automatic sweep (AA-02, AA-04)."""
import unittest

from support import configured, frx_writes, rig
from greybeard_aa30zero.profiles import BENCH_FW150


class T02(unittest.TestCase):
    def test_hello_status_send_nothing(self):
        sup, dev, tr, clock = rig()
        sup.hello()
        sup.status()
        sup.heartbeat()
        self.assertEqual(tr.writes, [])

    def test_configure_sends_only_ver(self):
        for profile in (None, BENCH_FW150):
            kw = {} if profile is None else {"profile": profile}
            sup, dev, tr, clock = configured(**kw)
            self.assertEqual(tr.writes, [b"ver\r\n"])
            self.assertEqual(dev.frx_count, 0)
            self.assertEqual(sup.state, "READY")

    def test_no_auto_sweep_while_ready_or_complete(self):
        sup, dev, tr, clock = configured()
        for _ in range(2000):
            sup.poll()
        self.assertEqual(frx_writes(tr), [])
        self.assertEqual(sup.state, "READY")
        self.assertEqual(sup.measure()["reason"], "SESSION_LOST")   # 20 s idle: heartbeat stale
        sup.heartbeat()
        self.assertTrue(sup.measure()["ok"])
        sup.run_until_idle()
        self.assertEqual(sup.state, "COMPLETE")
        for _ in range(2000):
            sup.poll()
        self.assertEqual(len(frx_writes(tr)), 1)
        self.assertEqual(dev.frx_count, 1)

    def test_silent_window_precedes_ver(self):
        sup, dev, tr, clock = configured()
        tx = [e for e in tr.trace if e["dir"] == "tx"]
        opened = [e for e in tr.trace if e["dir"] == "open"][0]
        self.assertGreaterEqual(tx[0]["t_s"] - opened["t_s"], sup.profile.silent_window_s)


if __name__ == "__main__":
    unittest.main()
