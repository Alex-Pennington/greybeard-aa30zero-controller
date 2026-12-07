"""Serial adapter: one sweep per explicit call, approval required. Tested only
against MockTransport and injected pre-open checks; no port is opened."""
import json
import os
import sys
import unittest

from support import BENCH_FW150, FakeClock, MockTransport, analyzer_for, local_tmpdir, PKG
from greybeard_aa30zero import serial_adapter as sa
from greybeard_aa30zero.request import validate_request

PORT = "/dev/ttyACM0"   # a string only: transport_factory is always a mock here


def token(**over):
    t = {"gate": "KIOSK_SWEEP", "approver": "test-approver", "date": "2026-12-07",
         "stimulus": {"center_hz": 14_500_000, "span_hz": 1_000_000, "points_arg": 2},
         "attestations": {"isolated_dummy_load": True, "no_transmitter_path": True,
                          "operator_at_bench_can_unplug": True}}
    t.update(over)
    return t


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self._tmp = local_tmpdir()
        self.dir = self._tmp.name
        self.path = os.path.join(self.dir, "approval.json")
        self.lock = os.path.join(self.dir, "local-sweep.lock")
        self.req = validate_request(14_500_000, 1_000_000, 2, 50.0, BENCH_FW150)
        self.clock = FakeClock()
        self.dev = analyzer_for(BENCH_FW150)
        self.made = []
        self.events = []

    def tearDown(self):
        self._tmp.cleanup()

    def write_token(self, t):
        with open(self.path, "w", encoding="ascii") as f:
            json.dump(t, f)

    def factory(self, port, baud):
        self.events.append(("open_factory", os.path.exists(self.path)))
        self.assertEqual((port, baud), (PORT, 38400))
        tr = MockTransport(self.clock, self.dev)
        self.made.append(tr)
        return tr

    def checks_ok(self, port):
        self.events.append(("checks", os.path.exists(self.path)))
        return [("vid_pid", True, "2341:0043"), ("no_holder", True, "")]

    def adapter(self, checks=None, path="default"):
        return sa.SerialSweepAdapter(PORT, self.path if path == "default" else path,
                                     transport_factory=self.factory, clock=self.clock,
                                     pre_open_checks=checks or self.checks_ok,
                                     lock_path=self.lock)

    def test_module_import_does_not_import_pyserial(self):
        self.assertNotIn("serial", sys.modules)

    def test_refuses_without_token(self):
        for path in (None, self.path):
            with self.assertRaises(sa.Refused) as cm:
                self.adapter(path=path).run_once(self.req)
            self.assertEqual(cm.exception.reason, "APPROVAL_REQUIRED")
        self.assertEqual(self.made, [])
        self.assertEqual(self.dev.commands, [])

    def test_refuses_bad_tokens(self):
        bads = [token(gate="B03"), token(approver=""), token(date="today"),
                token(stimulus={"center_hz": 14_500_000, "span_hz": 1_000_000, "points_arg": 3}),
                token(stimulus={"center_hz": 14_500_000, "span_hz": 1_000_000, "points_arg": True}),
                token(attestations={"isolated_dummy_load": True, "no_transmitter_path": True,
                                    "operator_at_bench_can_unplug": False}),
                token(attestations={"isolated_dummy_load": True}),
                token(extra="x"), ["not", "an", "object"]]
        for t in bads:
            self.write_token(t)
            with self.assertRaises(sa.Refused, msg=str(t)) as cm:
                self.adapter().run_once(self.req)
            self.assertEqual(cm.exception.reason, "APPROVAL_REQUIRED")
            self.assertTrue(os.path.exists(self.path), "bad token must not be consumed")
        self.assertEqual(self.made, [])

    def test_pre_open_check_failure_does_not_open_or_consume(self):
        self.write_token(token())
        with self.assertRaises(sa.Refused) as cm:
            self.adapter(checks=lambda p: [("vid_pid", False, "1234:5678")]).run_once(self.req)
        self.assertEqual(cm.exception.reason, "PRE_OPEN_CHECK")
        self.assertEqual(self.made, [])
        self.assertTrue(os.path.exists(self.path))

    def test_refuses_non_explicit_port(self):
        self.write_token(token())
        for port in ("", "COM3", "/dev/ttyS0", "/dev/../dev/ttyACM0", "auto", None):
            a = sa.SerialSweepAdapter(port, self.path, transport_factory=self.factory,
                                      clock=self.clock, pre_open_checks=self.checks_ok,
                                      lock_path=self.lock)
            with self.assertRaises(sa.Refused):
                a.run_once(self.req)
        self.assertEqual(self.made, [])

    def test_one_sweep_happy_path_and_single_use(self):
        self.write_token(token())
        a = self.adapter()
        res = a.run_once(self.req)
        self.assertEqual(res.status, "COMPLETE", res.detail)
        self.assertFalse(res.simulated)
        tr = self.made[0]
        self.assertEqual(tr.writes, [b"ver\r\n", b"fq14500000\r\n", b"sw1000000\r\n", b"frx2\r\n"])
        self.assertEqual(tr.opens, 1)
        self.assertFalse(tr.is_open)
        # token: validated (present) at check time, consumed before the open
        self.assertEqual(self.events, [("checks", True), ("open_factory", False)])
        self.assertTrue(os.path.exists(self.path + ".used"))
        # silent window before the first write
        tx0 = [e for e in tr.trace if e["dir"] == "tx"][0]["t_s"]
        self.assertGreaterEqual(tx0, BENCH_FW150.silent_window_s)
        with self.assertRaises(sa.Refused):
            a.run_once(self.req)                      # same adapter: refused
        with self.assertRaises(sa.Refused) as cm:
            self.adapter().run_once(self.req)         # new adapter, token used
        self.assertEqual(cm.exception.reason, "APPROVAL_REQUIRED")
        self.assertEqual(len(self.made), 1)
        self.assertEqual(self.dev.frx_count, 1)

    def test_used_marker_blocks_new_token(self):
        self.write_token(token())
        open(self.path + ".used", "w").close()
        with self.assertRaises(sa.Refused):
            self.adapter().run_once(self.req)

    def test_ver_mismatch_stops_before_fq(self):
        self.dev = analyzer_for(BENCH_FW150, ver="AA-30 ZERO 149")
        self.write_token(token())
        res = self.adapter().run_once(self.req)
        self.assertEqual((res.status, res.reason), ("NOT_RUN", "UNKNOWN_PROFILE"))
        self.assertEqual(self.made[0].writes, [b"ver\r\n"])

    def test_fq_without_ok_stops_before_sw_and_frx(self):
        self.dev = analyzer_for(BENCH_FW150, reply_override={"fq": []})
        self.write_token(token())
        res = self.adapter().run_once(self.req)
        self.assertEqual((res.status, res.reason), ("NOT_RUN", "TIMEOUT"))
        self.assertEqual(self.made[0].writes, [b"ver\r\n", b"fq14500000\r\n"])

    def test_bytes_in_silent_window_abort(self):
        self.dev = analyzer_for(BENCH_FW150, open_noise=b'"(F@.\xe1')   # B02 first-run burst
        self.write_token(token())
        res = self.adapter().run_once(self.req)
        self.assertEqual((res.status, res.reason), ("NOT_RUN", "REPLAY"))
        self.assertEqual(self.made[0].writes, [])

    def test_no_write_after_frx_even_on_bad_data(self):
        self.dev = analyzer_for(BENCH_FW150, frx_hook=lambda ls: ls[:1] + ["junk"] + ls[1:])
        self.write_token(token())
        res = self.adapter().run_once(self.req)
        self.assertEqual((res.status, res.reason), ("INVALID", "BAD_RECORD"))
        self.assertEqual(self.made[0].writes[-1], b"frx2\r\n")
        self.assertFalse(self.made[0].is_open)

    def test_open_failure_is_not_run(self):
        self.write_token(token())

        def factory(port, baud):
            tr = MockTransport(self.clock, self.dev, disconnect_at=0.0)
            self.made.append(tr)
            return tr
        a = sa.SerialSweepAdapter(PORT, self.path, transport_factory=factory, clock=self.clock,
                                  pre_open_checks=self.checks_ok, lock_path=self.lock)
        res = a.run_once(self.req)
        self.assertEqual((res.status, res.reason), ("NOT_RUN", "SESSION_LOST"))

    def test_write_guard(self):
        from greybeard_aa30zero.transaction import FULL_STEPS, Transaction, run_to_end
        tr = MockTransport(self.clock, self.dev)
        tr.open()
        tx = Transaction(transport=tr, clock=self.clock, profile=BENCH_FW150, steps=FULL_STEPS,
                         request=self.req)
        run_to_end(tx)
        with self.assertRaises(AssertionError):
            tx._write(b"ver\r\n")

    def test_pyserial_transport_constructs_without_opening(self):
        t = sa.PySerialTransport(PORT, 38400)
        self.assertFalse(t.is_open)
        self.assertNotIn("serial", sys.modules)

    def test_pyserial_import_confined_to_adapter_source(self):
        for f in os.listdir(PKG):
            if f.endswith(".py") and f != "serial_adapter.py":
                with open(os.path.join(PKG, f), encoding="utf-8") as fh:
                    src = fh.read()
                self.assertNotIn("import serial", src, f)


if __name__ == "__main__":
    unittest.main()
