"""Ruling C (standing approval widened to bench standards) and the `--fixture`
label. Offline: MockTransport, FakeClock and injected pre-open checks only. No
port is opened; the standing file, token and lock live under <worktree>/.tmp."""
import io
import json
import os
import unittest

from support import BENCH_FW150, FakeClock, MockTransport, ROOT, analyzer_for, local_tmpdir
from greybeard_aa30zero import cli, kiosk
from greybeard_aa30zero import serial_adapter as sa

REQ = dict(center_hz=14_500_000, span_hz=1_000_000, points_arg=2)
SWEEP_ARGS = ["--center-hz", "14500000", "--span-hz", "1000000", "--points", "2"]
OPTION_C = ("Standing approval also covers kiosk sweeps into an open, a short, a 50 Ω "
            "load, or a coax with no far-end connection or with a resistor on it. Still "
            "bench only, one sweep per click, never an antenna or transmitter path.")
SIX = ["dummy-load", "open", "short", "load", "coax-open", "coax-terminated"]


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

    def write_standing(self, doc, ensure_ascii=True):
        with open(self.standing, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=ensure_ascii)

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

    def assert_refused_before_open(self, out, reason="APPROVAL_REQUIRED"):
        self.assertEqual((out["status"], out["reason"], out["frx_sent"]),
                         ("REFUSED", reason, False))
        self.assertEqual((self.made, self.checked), ([], []))


class RulingCForm(Base):
    def test_example_file_is_the_required_record(self):
        with open(os.path.join(ROOT, "config", "standing-approval-c.example.json"),
                  encoding="ascii") as f:
            doc = json.load(f)
        self.assertEqual(doc, sa.STANDING_REQUIRED_C)
        self.assertEqual(doc["ruling"], "Ruling C")
        self.assertEqual(doc["ruling_option"], "Extend to bench standards (Recommended)")
        self.assertEqual(doc["ruling_text"], OPTION_C)
        self.assertEqual(doc["widens"], "Ruling A")
        self.assertEqual(doc["attestation"], "bench, standards or dummy load or bench coax, "
                                             "no antenna, no transmitter path")

    def test_ruling_a_form_unchanged(self):
        with open(os.path.join(ROOT, "config", "standing-approval.example.json")) as f:
            self.assertEqual(json.load(f), sa.STANDING_REQUIRED)
        self.assertEqual(sa.STANDING_REQUIRED["ruling"], "Ruling A")
        self.assertEqual(sa.STANDING_REQUIRED["attestation"],
                         "bench, dummy load, no antenna, no transmitter path")
        self.assertNotIn("widens", sa.STANDING_REQUIRED)

    def test_both_forms_accepted(self):
        for form in (sa.STANDING_REQUIRED, sa.STANDING_REQUIRED_C):
            self.write_standing(form)
            out = self.run_standing()
            self.assertEqual(out["status"], "COMPLETE", out["detail"])
            self.assertEqual(out["approval_basis"]["ruling"], form["ruling"])
            self.assertEqual(out["metadata"]["approval_ruling"], form["ruling"])
            self.assertEqual(out["approval_basis"]["attestation"], form["attestation"])
        self.assertEqual(out["approval_basis"]["widens"], "Ruling A")

    def test_literal_omega_also_reads(self):
        self.write_standing(sa.STANDING_REQUIRED_C, ensure_ascii=False)
        self.assertEqual(self.run_standing(fixture="short")["status"], "COMPLETE")

    def test_bad_ruling_c_files_refuse_before_open(self):
        c = sa.STANDING_REQUIRED_C
        bads = [dict(c, attestation=sa.STANDING_REQUIRED["attestation"]),   # A's attestation
                dict(c, ruling_text=OPTION_C.replace("Ω", "ohm")),
                dict(c, ruling_option="Extend to bench standards"),
                dict(c, ruling="Ruling B"),
                {k: v for k, v in c.items() if k != "widens"},
                dict(sa.STANDING_REQUIRED, widens="Ruling A"),               # A form + C field
                dict(sa.STANDING_REQUIRED, attestation=c["attestation"]),    # A with C text
                dict(c, extra=1)]
        for doc in bads:
            self.write_standing(doc)
            out = self.run_standing(fixture="open")
            self.assert_refused_before_open(out)
            self.assertEqual(out["approval_basis"], {"kind": "standing", "accepted": False})

    def test_note_field_allowed(self):
        self.write_standing(dict(sa.STANDING_REQUIRED_C, note="created by the coordinator"))
        self.assertEqual(self.run_standing(fixture="load")["status"], "COMPLETE")


class FixtureLabel(Base):
    def test_ruling_c_accepts_each_fixture(self):
        self.write_standing(sa.STANDING_REQUIRED_C)
        for fx in SIX:
            out = self.run_standing(fixture=fx)
            self.assertEqual(out["status"], "COMPLETE", (fx, out["detail"]))
            for rec in (out["approval_basis"]["fixture"], out["metadata"]["fixture"]):
                self.assertEqual(rec["name"], fx)
                self.assertFalse(rec["defaulted"])
                self.assertIs(rec["verified_by_software"], False)
                self.assertIn("cannot verify", rec["notice"])
        self.assertEqual(len(self.made), len(SIX))
        for tr in self.made:
            self.assertEqual([w for w in tr.writes if w.startswith(b"frx")], [b"frx2\r\n"])

    def test_ruling_a_accepts_dummy_load(self):
        self.write_standing(sa.STANDING_REQUIRED)
        out = self.run_standing(fixture="dummy-load")
        self.assertEqual(out["status"], "COMPLETE")
        self.assertEqual(out["approval_basis"]["fixture"]["name"], "dummy-load")

    def test_ruling_a_refuses_every_other_fixture(self):
        self.write_standing(sa.STANDING_REQUIRED)
        for fx in SIX[1:]:
            out = self.run_standing(fixture=fx)
            self.assert_refused_before_open(out)
            self.assertIn("Ruling A", out["detail"])
            self.assertIn(fx, out["detail"])
        self.assertFalse(os.path.exists(self.lock))   # refused before the lock was taken

    def test_default_is_dummy_load_and_unchanged(self):
        for form in (sa.STANDING_REQUIRED, sa.STANDING_REQUIRED_C):
            self.write_standing(form)
            out = self.run_standing()                  # no fixture argument at all
            self.assertEqual(out["status"], "COMPLETE")
            rec = out["approval_basis"]["fixture"]
            self.assertEqual((rec["name"], rec["defaulted"]), ("dummy-load", True))
            self.assertEqual(out["metadata"]["fixture"], rec)

    def test_unknown_fixture_refused(self):
        self.write_standing(sa.STANDING_REQUIRED_C)
        out = self.run_standing(fixture="antenna")
        self.assert_refused_before_open(out, reason="BAD_RANGE")

    def test_token_path_default_and_refusal(self):
        path = os.path.join(self.dir, "approval.json")

        def write_token():
            with open(path, "w", encoding="ascii") as f:
                json.dump({"gate": "KIOSK_SWEEP", "approver": "test", "date": "2026-12-07",
                           "stimulus": {"center_hz": 14_500_000, "span_hz": 1_000_000,
                                        "points_arg": 2},
                           "attestations": {"isolated_dummy_load": True,
                                            "no_transmitter_path": True,
                                            "operator_at_bench_can_unplug": True}}, f)
        write_token()
        run = dict(port="/dev/ttyACM0", approval=path, clock=self.clock,
                   transport_factory=self.factory, pre_open_checks=self.checks,
                   lock_path=self.lock, **REQ)
        out = kiosk.kiosk_sweep(fixture="open", **run)
        self.assert_refused_before_open(out)
        self.assertTrue(os.path.exists(path))           # token not consumed
        self.assertFalse(os.path.exists(path + ".used"))
        out = kiosk.kiosk_sweep(**run)
        self.assertEqual(out["status"], "COMPLETE")
        b = out["approval_basis"]
        self.assertIsNone(b["ruling"])
        self.assertEqual((b["fixture"]["name"], b["fixture"]["defaulted"]), ("dummy-load", True))
        self.assertIsNone(out["metadata"]["approval_ruling"])

    def test_simulated_output_has_no_fixture(self):
        out = kiosk.kiosk_sweep(simulate=True, **REQ)
        self.assertNotIn("fixture", out["approval_basis"])
        self.assertNotIn("fixture", out["metadata"])
        out = kiosk.kiosk_sweep(simulate=True, fixture="open", **REQ)
        self.assertEqual((out["status"], out["reason"]), ("REFUSED", "BAD_RANGE"))


class Cli(Base):
    def run_cli(self, argv):
        buf = io.StringIO()
        code = cli.main(argv, stdin=io.StringIO(), stdout=buf)
        return code, buf.getvalue()

    def test_fixture_choices(self):
        with self.assertRaises(SystemExit) as cm:
            self.run_cli(["sweep", "--port", "/dev/ttyACM0", "--standing", "--fixture",
                          "antenna"] + SWEEP_ARGS)
        self.assertEqual(cm.exception.code, 2)
        self.assertEqual(list(sa.FIXTURES), SIX)

    def test_simulate_takes_no_fixture(self):
        code, out = self.run_cli(["sweep", "--simulate", "--fixture", "open"] + SWEEP_ARGS)
        self.assertEqual((code, out), (2, ""))

    def test_cli_passes_fixture(self):
        seen = {}

        def fake(**kw):
            seen.update(kw)
            return kiosk.refused_output("APPROVAL_REQUIRED", "test", simulated=False,
                                        approval_basis={"kind": "standing",
                                                        "accepted": False})
        orig = cli.kiosk_sweep
        cli.kiosk_sweep = fake
        try:
            self.run_cli(["sweep", "--port", "/dev/ttyACM0", "--standing", "--fixture",
                          "coax-terminated"] + SWEEP_ARGS)
            self.assertEqual(seen["fixture"], "coax-terminated")
            self.run_cli(["sweep", "--port", "/dev/ttyACM0", "--standing"] + SWEEP_ARGS)
            self.assertIsNone(seen["fixture"])
        finally:
            cli.kiosk_sweep = orig


if __name__ == "__main__":
    unittest.main()
