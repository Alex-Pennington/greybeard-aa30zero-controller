"""Every real sweep takes the sweep lock, per-run-token runs as well as
standing runs (DECISIONS "Rulings A and B"). A held lock refuses with BUSY
before the pre-open checks, before the token is consumed and before any open;
nothing waits or retries. Offline: MockTransport and injected checks only; the
lock file lives under <worktree>/.tmp."""
import json
import os
import unittest

from support import BENCH_FW150, FakeClock, MockTransport, analyzer_for, local_tmpdir
from greybeard_aa30zero import kiosk
from greybeard_aa30zero import serial_adapter as sa
from greybeard_aa30zero.request import validate_request

PORT = "/dev/ttyACM0"   # a string only: transport_factory is always a mock here
REQ = dict(center_hz=14_500_000, span_hz=1_000_000, points_arg=2)
TOKEN = {"gate": "KIOSK_SWEEP", "approver": "test", "date": "2026-12-07",
         "stimulus": dict(REQ),
         "attestations": {"isolated_dummy_load": True, "no_transmitter_path": True,
                          "operator_at_bench_can_unplug": True}}


class TokenRunsLock(unittest.TestCase):
    def setUp(self):
        self._tmp = local_tmpdir()
        self.dir = self._tmp.name
        self.token = os.path.join(self.dir, "approval.json")
        self.lock = os.path.join(self.dir, "local-sweep.lock")
        with open(self.token, "w", encoding="ascii") as f:
            json.dump(TOKEN, f)
        self.req = validate_request(REQ["center_hz"], REQ["span_hz"], REQ["points_arg"], 50.0,
                                    BENCH_FW150)
        self.clock = FakeClock()
        self.dev = analyzer_for(BENCH_FW150)
        self.made = []
        self.checked = []

    def tearDown(self):
        self._tmp.cleanup()

    def factory(self, port, baud):
        tr = MockTransport(self.clock, self.dev)
        self.made.append(tr)
        return tr

    def checks(self, port):
        self.checked.append(port)
        return [("vid_pid", True, "mock")]

    def adapter(self, **kw):
        args = dict(transport_factory=self.factory, clock=self.clock,
                    pre_open_checks=self.checks, lock_path=self.lock)
        args.update(kw)
        return sa.SerialSweepAdapter(PORT, self.token, **args)

    def test_held_lock_refuses_busy_and_keeps_token(self):
        held = sa.SweepLock(self.lock)
        held.acquire()
        try:
            with self.assertRaises(sa.Refused) as cm:
                self.adapter().run_once(self.req)
        finally:
            held.release()
        self.assertEqual(cm.exception.reason, "BUSY")
        self.assertEqual((self.made, self.checked), ([], []))
        self.assertTrue(os.path.exists(self.token), "BUSY must not consume the token")
        self.assertFalse(os.path.exists(self.token + ".used"))
        self.assertEqual(self.dev.frx_count, 0)
        # once the lock is free, the same token runs
        self.assertEqual(self.adapter().run_once(self.req).status, "COMPLETE")

    def test_lock_held_for_the_whole_token_run(self):
        seen = []

        def factory(port, baud):
            other = sa.SweepLock(self.lock)
            try:
                other.acquire()
                seen.append("acquired")
                other.release()
            except sa.Refused as e:
                seen.append(e.reason)
            return self.factory(port, baud)
        self.assertEqual(self.adapter(transport_factory=factory).run_once(self.req).status,
                         "COMPLETE")
        self.assertEqual(seen, ["BUSY"])
        again = sa.SweepLock(self.lock)        # released after the run
        again.acquire()
        again.release()

    def test_lock_released_after_refusal(self):
        with self.assertRaises(sa.Refused) as cm:
            self.adapter(pre_open_checks=lambda p: [("vid_pid", False, "1234:5678")]
                         ).run_once(self.req)
        self.assertEqual(cm.exception.reason, "PRE_OPEN_CHECK")
        again = sa.SweepLock(self.lock)
        again.acquire()
        again.release()

    def test_bad_token_refused_before_lock(self):
        with open(self.token, "w", encoding="ascii") as f:
            json.dump(dict(TOKEN, gate="B03"), f)
        held = sa.SweepLock(self.lock)
        held.acquire()
        try:
            with self.assertRaises(sa.Refused) as cm:
                self.adapter().run_once(self.req)
        finally:
            held.release()
        self.assertEqual(cm.exception.reason, "APPROVAL_REQUIRED")

    def test_default_lock_path_is_the_shared_one(self):
        a = sa.SerialSweepAdapter(PORT, self.token)
        self.assertEqual(a.lock_path, sa.SWEEP_LOCK_PATH)

    def test_kiosk_token_run_busy(self):
        held = sa.SweepLock(self.lock)
        held.acquire()
        try:
            out = kiosk.kiosk_sweep(port=PORT, approval=self.token, lock_path=self.lock,
                                    clock=self.clock, transport_factory=self.factory,
                                    pre_open_checks=self.checks, **REQ)
        finally:
            held.release()
        self.assertEqual((out["status"], out["reason"], out["frx_sent"]),
                         ("REFUSED", "BUSY", False))
        self.assertEqual(kiosk.exit_code(out), 1)
        self.assertEqual(out["approval_basis"], {"kind": "per-run-token", "accepted": False})
        self.assertTrue(os.path.exists(self.token))
        self.assertEqual(self.made, [])

    def test_kiosk_token_and_standing_share_one_lock(self):
        # a token run in progress makes a standing run BUSY, through kiosk_sweep
        standing = os.path.join(self.dir, "local-standing-approval.json")
        with open(standing, "w", encoding="ascii") as f:
            json.dump(sa.STANDING_REQUIRED, f)
        inner = []

        def factory(port, baud):
            inner.append(kiosk.kiosk_sweep(port=PORT, standing=True, standing_path=standing,
                                           lock_path=self.lock, clock=self.clock,
                                           transport_factory=self.factory,
                                           pre_open_checks=self.checks, **REQ))
            return self.factory(port, baud)
        out = kiosk.kiosk_sweep(port=PORT, approval=self.token, lock_path=self.lock,
                                clock=self.clock, transport_factory=factory,
                                pre_open_checks=self.checks, **REQ)
        self.assertEqual(out["status"], "COMPLETE")
        self.assertEqual((inner[0]["status"], inner[0]["reason"]), ("REFUSED", "BUSY"))
        self.assertEqual(out["approval_basis"]["lock"], self.lock)


if __name__ == "__main__":
    unittest.main()
