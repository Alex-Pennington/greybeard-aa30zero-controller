"""T18 - protocol malformed/oversize/replay/heartbeat/session loss (AA-06, AA-09, AA-19)."""
import json
import unittest

from support import BOOT, frx_writes, rig
from greybeard_aa30zero.jsonl import MAX_REQUEST, JsonLineServer


def req(i, op, **kw):
    d = {"v": 1, "id": i, "op": op}
    d.update(kw)
    return json.dumps(d).encode()


CFG = dict(boot_id=BOOT, center_hz=1_000_000, span_hz=200_000, points_arg=2, reference_ohm=50)


class T18(unittest.TestCase):
    def setUp(self):
        self.sup, self.dev, self.tr, self.clock = rig()
        self.s = JsonLineServer(self.sup, cache_size=4)

    def bad(self, raw, reason="BAD_FRAME"):
        r = self.s.handle(raw)
        self.assertFalse(r["ok"], raw)
        self.assertEqual(r["reason"], reason, raw)
        self.assertTrue(r["simulation"])
        return r

    def test_malformed(self):
        for raw in (b"", b"{", b"[]", b"null", b'"x"', b"{'v':1}", b"\xff\xfe",
                    b'{"v":1,"id":1,"op":"status"} extra',
                    b'{"v":1,"id":1,"op":"status","x":NaN}'):
            self.bad(raw)

    def test_oversize(self):
        pad = b" " * (MAX_REQUEST - len(req(1, "status")))
        r = self.s.handle(req(1, "status") + pad)
        self.assertTrue(r["ok"])
        self.bad(req(2, "status") + pad + b" ")

    def test_duplicate_keys_types_fields_ops(self):
        self.bad(b'{"v":1,"id":1,"id":2,"op":"status"}')
        self.bad(b'{"v":2,"id":1,"op":"status"}')
        self.bad(b'{"v":true,"id":1,"op":"status"}')
        self.bad(b'{"v":1,"id":-1,"op":"status"}')
        self.bad(b'{"v":1,"id":1.0,"op":"status"}')
        self.bad(b'{"v":1,"id":true,"op":"status"}')
        self.bad(b'{"v":1,"id":"1","op":"status"}')
        self.bad(req(1, "status", boot_id=BOOT))          # unknown field for status
        self.bad(req(1, "frx", boot_id=BOOT))             # unsupported op
        self.bad(req(1, "reboot"))
        self.bad(req(1, "measure"))                       # missing boot_id
        self.bad(req(1, "configure", **dict(CFG, center_hz=1e6)))
        self.bad(req(1, "configure", **dict(CFG, points_arg=True)))
        self.bad(req(1, "configure", **dict(CFG, reference_ohm="50")))
        self.assertEqual(self.tr.writes, [])

    def test_replay_cached_without_second_sweep(self):
        self.assertTrue(self.s.handle(req(1, "configure", **CFG))["ok"])
        first = self.s.handle(req(2, "measure", boot_id=BOOT))
        self.assertTrue(first["ok"])
        again = self.s.handle(req(2, "measure", boot_id=BOOT))
        self.assertEqual(again, first)
        self.assertEqual(len(frx_writes(self.tr)), 1)
        self.bad(req(2, "cancel", boot_id=BOOT), "REPLAY")      # conflicting payload
        self.bad(req(1, "measure", boot_id=BOOT), "REPLAY")     # id 1 cached with other payload
        self.assertEqual(len(frx_writes(self.tr)), 1)

    def test_older_than_cache_rejected_and_cache_bounded(self):
        for i in range(10, 20):
            self.assertTrue(self.s.handle(req(i, "status"))["ok"])
        self.assertLessEqual(len(self.s._cache), 4)
        self.bad(req(11, "status"), "REPLAY")      # evicted and older
        self.assertTrue(self.s.handle(req(19, "status"))["ok"])  # cached, same payload

    def test_wrong_boot_id(self):
        r = self.bad(req(1, "measure", boot_id="other"), "SESSION_LOST")
        self.assertEqual(r["boot_id"], BOOT)

    def test_heartbeat_stale_denies_measure(self):
        self.assertTrue(self.s.handle(req(1, "configure", **CFG))["ok"])
        self.clock.wait(self.sup.heartbeat_timeout_s + 1)
        self.bad(req(2, "measure", boot_id=BOOT), "SESSION_LOST")
        self.assertEqual(frx_writes(self.tr), [])
        self.assertTrue(self.s.handle(req(3, "heartbeat", boot_id=BOOT))["ok"])
        self.assertTrue(self.s.handle(req(4, "measure", boot_id=BOOT))["ok"])

    def test_full_flow_and_export(self):
        self.assertEqual(self.s.handle(req(1, "hello"))["state"], "DISARMED")
        self.assertTrue(self.s.handle(req(2, "configure", **CFG))["ok"])
        r = self.s.handle(req(3, "measure", boot_id=BOOT))
        self.assertEqual(r["state"], "COMPLETE")
        self.assertIn("RF state UNKNOWN", r["data"]["notice"])
        e = self.s.handle(req(4, "export", boot_id=BOOT))
        self.assertTrue(e["ok"])
        self.assertTrue(e["data"]["metadata"]["simulated"])
        self.assertTrue(self.s.handle(req(5, "acknowledge", boot_id=BOOT))["ok"])
        self.assertEqual(self.sup.state, "DISARMED")


if __name__ == "__main__":
    unittest.main()
