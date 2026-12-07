"""Kiosk entry point and CLI, offline. Real mode is exercised only with an
injected mock transport factory; without one it must refuse before any open."""
import io
import json
import os
import sys
import unittest

from support import BENCH_FW150, FakeClock, MockTransport, analyzer_for, local_tmpdir
from greybeard_aa30zero import cli, kiosk


def run_cli(argv, stdin=""):
    out = io.StringIO()
    code = cli.main(argv, stdin=io.StringIO(stdin), stdout=out)
    return code, out.getvalue()


class KioskTests(unittest.TestCase):
    def test_simulate_b03_output_shape(self):
        code, text = run_cli(["sweep", "--simulate", "--center-hz", "14500000",
                              "--span-hz", "1000000", "--points", "2", "--load", "b03-replay",
                              "--csv"])
        self.assertEqual(code, 0)
        d = json.loads(text)
        self.assertEqual(d["status"], "COMPLETE")
        self.assertTrue(d["simulated"])
        self.assertTrue(d["validity"]["simulated"])
        self.assertEqual(d["validity"]["calibration"], "UNCALIBRATED")
        self.assertFalse(d["validity"]["profile_hardware_verified"])
        self.assertEqual(d["profile"]["profile_id"], "aa30zero-fw150-bench")
        self.assertEqual(d["rf_state"], "UNKNOWN")
        self.assertTrue(d["notice"].startswith("RF state UNKNOWN after frx"))
        self.assertEqual(len(d["records"]), 3)
        self.assertIn("swr", d["records"][0]["metrics"])
        self.assertIn("csv", d)
        self.assertNotIn("serial", sys.modules)

    def test_simulate_profiles_and_loads(self):
        for prof in ("sim-n", "sim-n-plus-1", "aa30zero-fw150-bench"):
            code, text = run_cli(["sweep", "--simulate", "--profile", prof, "--center-hz",
                                  "7100000", "--span-hz", "200000", "--points", "4",
                                  "--load", "100"])
            self.assertEqual(code, 0, text)
            d = json.loads(text)
            self.assertAlmostEqual(d["records"][0]["metrics"]["swr"], 2.0, places=9)

    def test_simulate_unknown_profile_refused(self):
        code, text = run_cli(["sweep", "--simulate", "--profile", "unknown", "--center-hz",
                              "7100000", "--span-hz", "200000", "--points", "4"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(text)["reason"], "UNKNOWN_PROFILE")

    def test_bad_request_refused(self):
        code, text = run_cli(["sweep", "--simulate", "--center-hz", "40000000",
                              "--span-hz", "1000", "--points", "2"])
        self.assertEqual(code, 1)
        d = json.loads(text)
        self.assertEqual((d["status"], d["reason"], d["frx_sent"]), ("REFUSED", "BAD_RANGE", False))

    def test_b03_replay_only_for_b03_stimulus(self):
        code, text = run_cli(["sweep", "--simulate", "--center-hz", "7100000",
                              "--span-hz", "200000", "--points", "2", "--load", "b03-replay"])
        self.assertEqual(code, 1)

    def test_usage_errors(self):
        self.assertEqual(run_cli(["sweep", "--center-hz", "1000000", "--span-hz", "1000",
                                  "--points", "2"])[0], 2)
        self.assertEqual(run_cli(["sweep", "--simulate", "--port", "/dev/ttyACM0",
                                  "--center-hz", "1000000", "--span-hz", "1000",
                                  "--points", "2"])[0], 2)
        with self.assertRaises(SystemExit) as cm:
            run_cli(["sweep"])
        self.assertEqual(cm.exception.code, 2)

    def test_real_mode_without_approval_refuses_before_open(self):
        opened = []
        out = kiosk.kiosk_sweep(center_hz=14_500_000, span_hz=1_000_000, points_arg=2,
                                port="/dev/ttyACM0", approval=None,
                                transport_factory=lambda p, b: opened.append(p),
                                pre_open_checks=lambda p: opened.append("checks") or [])
        self.assertEqual((out["status"], out["reason"]), ("REFUSED", "APPROVAL_REQUIRED"))
        self.assertFalse(out["frx_sent"])
        self.assertEqual(opened, [])
        self.assertEqual(kiosk.exit_code(out), 1)

    def test_real_mode_with_mock_factory(self):
        with local_tmpdir() as d:
            path = os.path.join(d, "approval.json")
            with open(path, "w", encoding="ascii") as f:
                json.dump({"gate": "KIOSK_SWEEP", "approver": "test", "date": "2026-12-07",
                           "stimulus": {"center_hz": 14_500_000, "span_hz": 1_000_000,
                                        "points_arg": 2},
                           "attestations": {"isolated_dummy_load": True,
                                            "no_transmitter_path": True,
                                            "operator_at_bench_can_unplug": True}}, f)
            clock = FakeClock()
            out = kiosk.kiosk_sweep(
                center_hz=14_500_000, span_hz=1_000_000, points_arg=2,
                port="/dev/ttyACM0", approval=path, clock=clock,
                lock_path=os.path.join(d, "local-sweep.lock"),
                transport_factory=lambda p, b: MockTransport(clock, analyzer_for(BENCH_FW150)),
                pre_open_checks=lambda p: [("vid_pid", True, "mock")])
            self.assertEqual(out["status"], "COMPLETE")
            self.assertFalse(out["simulated"])
            self.assertFalse(out["validity"]["simulated"])
            self.assertIsNotNone(out["metadata"]["time"]["utc"])
            self.assertIn("RF state UNKNOWN", out["notice"])
            self.assertTrue(os.path.exists(path + ".used"))

    def test_real_mode_rejects_other_profiles(self):
        out = kiosk.kiosk_sweep(center_hz=14_500_000, span_hz=1_000_000, points_arg=2,
                                port="/dev/ttyACM0", approval=None, profile_id="sim-n")
        self.assertEqual(out["reason"], "UNKNOWN_PROFILE")

    def test_jsonl_cli(self):
        lines = "\n".join([
            '{"v":1,"id":1,"op":"hello"}',
            '{"v":1,"id":2,"op":"configure","boot_id":"sim-boot-1","center_hz":1000000,'
            '"span_hz":200000,"points_arg":2,"reference_ohm":50}',
            '{"v":1,"id":3,"op":"measure","boot_id":"sim-boot-1"}',
            '{"v":1,"id":4,"op":"export","boot_id":"sim-boot-1"}',
            "not json",
        ]) + "\n"
        code, text = run_cli(["jsonl"], lines)
        self.assertEqual(code, 0)
        rs = [json.loads(x) for x in text.splitlines()]
        self.assertEqual([r["ok"] for r in rs], [True, True, True, True, False])
        self.assertTrue(all(r["simulation"] for r in rs))
        self.assertEqual(rs[3]["data"]["metadata"]["completion"], "COMPLETE")

    def test_jsonl_unsafe_scenario_denies(self):
        lines = ('{"v":1,"id":1,"op":"configure","boot_id":"sim-boot-1","center_hz":1000000,'
                 '"span_hz":200000,"points_arg":2,"reference_ohm":50}\n'
                 '{"v":1,"id":2,"op":"measure","boot_id":"sim-boot-1"}\n')
        code, text = run_cli(["jsonl", "--scenario", "unsafe"], lines)
        rs = [json.loads(x) for x in text.splitlines()]
        self.assertEqual(rs[1]["reason"], "INTERLOCK_OPEN")


if __name__ == "__main__":
    unittest.main()
