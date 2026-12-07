"""Ruling A (standing approval, sweep lock, approval_basis) and the optional
post-sweep `off` (Ruling B). Offline: MockTransport, FakeClock and injected
pre-open checks only. No port is opened; the standing file and the lock live
under <worktree>/.tmp."""
import io
import json
import os
import unittest

from support import BENCH_FW150, FakeClock, MockTransport, ROOT, analyzer_for, local_tmpdir
from greybeard_aa30zero import cli, kiosk
from greybeard_aa30zero import serial_adapter as sa

REQ = dict(center_hz=14_500_000, span_hz=1_000_000, points_arg=2)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = local_tmpdir()
        self.dir = self._tmp.name
        self.standing = os.path.join(self.dir, "local-standing-approval.json")
        self.lock = os.path.join(self.dir, "local-sweep.lock")
        self.clock = FakeClock()
        self.dev = analyzer_for(BENCH_FW150, off_ok=True)
        self.made = []
        self.checked = []

    def tearDown(self):
        self._tmp.cleanup()

    def write_standing(self, doc=None):
        with open(self.standing, "w", encoding="ascii") as f:
            json.dump(sa.STANDING_REQUIRED if doc is None else doc, f)

    def factory(self, port, baud):
        tr = MockTransport(self.clock, self.dev)
        self.made.append(tr)
        return tr

    def checks(self, port):
        self.checked.append(port)
        return [("vid_pid", True, "mock")]

    def run_standing(self, **kw):
        args = dict(REQ, port="/dev/ttyACM0", standing=True, standing_path=self.standing,
                    lock_path=self.lock, clock=self.clock, transport_factory=self.factory,
                    pre_open_checks=self.checks)
        args.update(kw)
        return kiosk.kiosk_sweep(**args)


class StandingApproval(Base):
    def test_example_file_is_the_required_record(self):
        with open(os.path.join(ROOT, "config", "standing-approval.example.json")) as f:
            self.assertEqual(json.load(f), sa.STANDING_REQUIRED)
        self.assertEqual(sa.STANDING_REQUIRED["attestation"],
                         "bench, dummy load, no antenna, no transmitter path")
        self.assertTrue(sa.STANDING_APPROVAL_PATH.endswith(
            os.path.join("config", "local-standing-approval.json")))

    def test_one_sweep_per_invocation_not_consumed(self):
        self.write_standing()
        for i in range(2):                       # two separate clicks
            out = self.run_standing()
            self.assertEqual(out["status"], "COMPLETE", out["detail"])
            b = out["approval_basis"]
            self.assertEqual((b["kind"], b["accepted"], b["ruling"], b["ruling_option"]),
                             ("standing", True, "Ruling A", "Standing: manual, dummy load"))
            self.assertEqual(b["attestation"], sa.STANDING_REQUIRED["attestation"])
            self.assertTrue(os.path.exists(self.standing))
            self.assertFalse(os.path.exists(self.standing + ".used"))
        self.assertEqual(len(self.made), 2)
        for tr in self.made:
            self.assertEqual(tr.opens, 1)
            self.assertEqual([w for w in tr.writes if w.startswith(b"frx")], [b"frx2\r\n"])
            self.assertFalse(tr.is_open)
        self.assertEqual(self.dev.frx_count, 2)

    def test_bad_standing_files_refuse_before_open(self):
        bads = [dict(sa.STANDING_REQUIRED, attestation="bench, dummy load"),
                dict(sa.STANDING_REQUIRED, ruling_option="Test once, dummy load"),
                dict(sa.STANDING_REQUIRED, ruling_text="any sweep"),
                dict(sa.STANDING_REQUIRED, extra=1),
                {k: v for k, v in sa.STANDING_REQUIRED.items() if k != "relayed_by"},
                ["not", "an", "object"]]
        for doc in bads:
            self.write_standing(doc)
            out = self.run_standing()
            self.assertEqual((out["status"], out["reason"]), ("REFUSED", "APPROVAL_REQUIRED"))
            self.assertEqual(out["approval_basis"], {"kind": "standing", "accepted": False})
        os.remove(self.standing)
        out = self.run_standing()
        self.assertEqual(out["reason"], "APPROVAL_REQUIRED")
        self.assertEqual((self.made, self.checked), ([], []))

    def test_note_field_allowed(self):
        self.write_standing(dict(sa.STANDING_REQUIRED, note="created by the coordinator"))
        self.assertEqual(self.run_standing()["status"], "COMPLETE")

    def test_lock_held_refuses_busy_without_open(self):
        self.write_standing()
        held = sa.SweepLock(self.lock)
        held.acquire()
        try:
            out = self.run_standing()
        finally:
            held.release()
        self.assertEqual((out["status"], out["reason"], out["frx_sent"]),
                         ("REFUSED", "BUSY", False))
        self.assertEqual((self.made, self.checked), ([], []))
        self.assertEqual(self.run_standing()["status"], "COMPLETE")   # released after

    def test_lock_released_after_failure(self):
        self.write_standing()
        out = self.run_standing(pre_open_checks=lambda p: [("vid_pid", False, "1234:5678")])
        self.assertEqual(out["reason"], "PRE_OPEN_CHECK")
        again = sa.SweepLock(self.lock)
        again.acquire()
        again.release()

    def test_lock_held_during_sweep(self):
        self.write_standing()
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
        self.assertEqual(self.run_standing(transport_factory=factory)["status"], "COMPLETE")
        self.assertEqual(seen, ["BUSY"])

    def test_token_and_standing_together_refused(self):
        self.write_standing()
        out = self.run_standing(approval=os.path.join(self.dir, "t.json"))
        self.assertEqual(out["reason"], "APPROVAL_REQUIRED")
        self.assertEqual(self.made, [])
        code = cli.main(["sweep", "--port", "/dev/ttyACM0", "--approval", "t.json",
                         "--standing", "--center-hz", "14500000", "--span-hz", "1000000",
                         "--points", "2"], stdin=io.StringIO(), stdout=io.StringIO())
        self.assertEqual(code, 2)
        code = cli.main(["sweep", "--simulate", "--standing", "--center-hz", "14500000",
                         "--span-hz", "1000000", "--points", "2"],
                        stdin=io.StringIO(), stdout=io.StringIO())
        self.assertEqual(code, 2)


class ApprovalBasisEverywhere(Base):
    def test_simulated_output_and_refusal_carry_basis(self):
        out = kiosk.kiosk_sweep(simulate=True, **REQ)
        self.assertEqual(out["approval_basis"]["kind"], "simulation")
        out = kiosk.kiosk_sweep(simulate=True, center_hz=40_000_000, span_hz=1000, points_arg=2)
        self.assertEqual(out["status"], "REFUSED")
        self.assertEqual(out["approval_basis"]["kind"], "simulation")

    def test_token_path_unchanged_and_basis_recorded(self):
        path = os.path.join(self.dir, "approval.json")
        with open(path, "w", encoding="ascii") as f:
            json.dump({"gate": "KIOSK_SWEEP", "approver": "test", "date": "2026-12-07",
                       "stimulus": {"center_hz": 14_500_000, "span_hz": 1_000_000,
                                    "points_arg": 2},
                       "attestations": {"isolated_dummy_load": True,
                                        "no_transmitter_path": True,
                                        "operator_at_bench_can_unplug": True}}, f)
        out = kiosk.kiosk_sweep(port="/dev/ttyACM0", approval=path, clock=self.clock,
                                transport_factory=self.factory, pre_open_checks=self.checks,
                                lock_path=self.lock, **REQ)
        self.assertEqual(out["status"], "COMPLETE")
        b = out["approval_basis"]
        self.assertEqual((b["kind"], b["accepted"], b["gate"]), ("per-run-token", True,
                                                                 "KIOSK_SWEEP"))
        self.assertEqual(b["consumed_to"], path + ".used")
        out = kiosk.kiosk_sweep(port="/dev/ttyACM0", approval=path, clock=self.clock,
                                transport_factory=self.factory, pre_open_checks=self.checks,
                                lock_path=self.lock, **REQ)
        self.assertEqual(out["reason"], "APPROVAL_REQUIRED")
        self.assertEqual(out["approval_basis"], {"kind": "per-run-token", "accepted": False})

    def test_every_output_has_basis_key(self):
        for out in (kiosk.kiosk_sweep(simulate=True, **REQ),
                    kiosk.kiosk_sweep(port="/dev/ttyACM0", approval=None, **REQ),
                    kiosk.kiosk_sweep(port="/dev/ttyACM0", profile_id="sim-n", **REQ)):
            self.assertIn("approval_basis", out)
            self.assertIn("post_sweep_off", out)


class PostSweepOff(Base):
    def test_default_sends_no_off(self):
        self.write_standing()
        out = self.run_standing()
        self.assertIsNone(out["post_sweep_off"])
        self.assertNotIn(b"off\r\n", self.made[0].writes)
        self.assertEqual(self.dev.off_count, 0)

    def test_off_once_after_complete_sweep(self):
        self.write_standing()
        out = self.run_standing(off_after_sweep=True)
        self.assertEqual(out["status"], "COMPLETE")
        tr = self.made[0]
        self.assertEqual(tr.writes, [b"ver\r\n", b"fq14500000\r\n", b"sw1000000\r\n",
                                     b"frx2\r\n", b"off\r\n"])
        off = out["post_sweep_off"]
        self.assertEqual((off["sent"], off["verdict"], off["reply"], off["end"]),
                         (True, "OK", ["OK\r\n"], "quiet"))
        self.assertFalse(off["rf_off_verified"])
        self.assertIn("BR-2026-12-07-04", off["evidence"])
        self.assertEqual(out["rf_state"], "UNKNOWN")
        # off goes out only after the sweep's OK and the completion quiet window
        rx = [e for e in tr.trace if e["dir"] == "rx"]
        ok_t = [e["t_s"] for e in rx if bytes.fromhex(e["hex"]).endswith(b"OK\r\n")][-2]
        off_t = [e["t_s"] for e in tr.trace if e["dir"] == "tx"][-1]
        self.assertGreaterEqual(off_t - ok_t, BENCH_FW150.post_completion_quiet_s)
        self.assertFalse(tr.is_open)

    def test_off_silence_recorded(self):
        self.dev = analyzer_for(BENCH_FW150, off_ok=False)
        self.write_standing()
        off = self.run_standing(off_after_sweep=True)["post_sweep_off"]
        self.assertEqual((off["sent"], off["verdict"], off["reply"]), (True, "SILENCE", []))

    def test_no_off_when_sweep_incomplete(self):
        cases = [dict(frx_hook=lambda ls: ls[:-1]),                      # no trailing OK
                 dict(frx_hook=lambda ls: ls[:1] + ["junk"] + ls[1:]),    # bad record
                 dict(reply_override={"fq": []})]                         # no fq ack
        for kw in cases:
            self.made = []
            self.dev = analyzer_for(BENCH_FW150, off_ok=True, **kw)
            self.write_standing()
            out = self.run_standing(off_after_sweep=True)
            self.assertNotEqual(out["status"], "COMPLETE")
            self.assertNotIn(b"off\r\n", self.made[0].writes, kw)
            off = out["post_sweep_off"]
            self.assertEqual(off["sent"], False)
            self.assertIn("off is sent only after", off["not_sent_reason"])

    def test_simulated_cli_off(self):
        buf = io.StringIO()
        code = cli.main(["sweep", "--simulate", "--off-after-sweep", "--center-hz",
                         "14500000", "--span-hz", "1000000", "--points", "2"],
                        stdin=io.StringIO(), stdout=buf)
        self.assertEqual(code, 0)
        d = json.loads(buf.getvalue())
        self.assertEqual(d["post_sweep_off"]["verdict"], "OK")
        self.assertFalse(d["post_sweep_off"]["rf_off_verified"])


if __name__ == "__main__":
    unittest.main()
