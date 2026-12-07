"""AN07 - the `analyze` CLI end to end (synth -> cal-build -> metrics --cal ->
channels-eval -> tdr) and the invariants: analysis code never imports the sweep
path, never opens a port, never writes a file, never grants permission."""
import ast
import json
import os
import sys
import unittest

from analysis_fixtures import run_cli, write
from support import PKG, local_tmpdir
from greybeard_aa30zero import impedance as imp, synth

ANALYSIS_MODULES = ("sweepdata.py", "impedance.py", "calibration.py", "synth.py",
                    "channels.py", "baseline.py", "cable.py", "tdr.py", "analysis_cli.py")
SWEEP_PATH = {"serial_adapter", "kiosk", "transport", "transaction", "supervisor", "jsonl",
              "safety", "analyzer", "export", "serial", "subprocess", "fcntl", "os"}


def imported(path):
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), path)
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                out.add(node.module.split(".")[0])
            out |= {a.name for a in node.names}
    return out


class AN07Invariants(unittest.TestCase):
    def test_analysis_never_imports_the_sweep_path(self):
        for name in ANALYSIS_MODULES:
            mods = imported(os.path.join(PKG, name))
            self.assertFalse(mods & SWEEP_PATH, (name, mods & SWEEP_PATH))

    def test_no_file_writes_in_analysis_modules(self):
        for name in ANALYSIS_MODULES:
            with open(os.path.join(PKG, name), encoding="utf-8") as f:
                src = f.read()
            for bad in ('"w"', "'w'", '"wb"', '"a"', "write_text", "write_bytes", "rename(",
                        "unlink(", "remove("):
                self.assertNotIn(bad, src, (name, bad))


class AN07EndToEnd(unittest.TestCase):
    def test_sol_chain_through_cli(self):
        before = set(sys.modules)
        with local_tmpdir() as t:
            paths = {}
            for k in ("sol-open", "sol-short", "sol-load", "sol-dut"):
                code, doc = run_cli(["analyze", "synth", "--kind", k, "--center-hz", "15030000",
                                     "--span-hz", "29940000", "--points", "50"])
                self.assertEqual(code, 0)
                self.assertTrue(doc["synthetic"] and doc["simulated"])
                paths[k] = write(t, k + ".json", doc)
            listing = set(os.listdir(t))
            code, c = run_cli(["analyze", "cal-build", "--open", paths["sol-open"],
                               "--short", paths["sol-short"], "--load", paths["sol-load"],
                               "--plane", "synthetic plane"])
            self.assertEqual((code, c["schema"]), (0, "greybeard-aa30zero/sol-calibration/1"))
            self.assertEqual(set(os.listdir(t)), listing)        # nothing written
            cp = write(t, "cal.json", c)
            code, out = run_cli(["analyze", "metrics", "--input", paths["sol-dut"], "--cal", cp])
            self.assertEqual(code, 0)
            self.assertEqual(out["calibration"]["status"], "CALIBRATED")
            self.assertEqual(out["calibration"]["file"]["reference_plane"], "synthetic plane")
            for p in out["result"]["points"]:
                z = synth.rlc_z(p["frequency_hz"], **synth.SOL_DUT)
                self.assertAlmostEqual(p["r_ohm"], z.real, delta=1e-3 * abs(z))
                self.assertAlmostEqual(p["x_ohm"], z.imag, delta=1e-3 * abs(z))
            res = out["result"]["summary"]["resonances"]
            self.assertEqual([r["direction"] for r in res], ["RISING"])
            self.assertLess(abs(res[0]["frequency_hz"] - 15_915_494), 50e3)
            # uncalibrated: same file, visibly different answer, labelled so
            code, raw = run_cli(["analyze", "metrics", "--input", paths["sol-dut"]])
            self.assertEqual(raw["calibration"]["status"], "UNCALIBRATED")
            # the injected lead delay moves the raw X zero by about 0.9 MHz
            raw_f = raw["result"]["summary"]["resonances"][0]["frequency_hz"]
            self.assertGreater(abs(raw_f - 15_915_494), 500e3)
            # a B03-grid DUT is not covered by this calibration: refused, exit 1
            code, b03 = run_cli(["sweep", "--simulate", "--center-hz", "14500000",
                                 "--span-hz", "1000000", "--points", "2", "--load",
                                 "b03-replay"])
            bp = write(t, "b03.json", b03)
            code, out = run_cli(["analyze", "metrics", "--input", bp, "--cal", cp])
            self.assertEqual((code, out["status"]), (1, "REFUSED"))
            self.assertIn(out["reason"], ("FREQUENCY_NOT_COVERED", "MIXED_PROVENANCE"))
            code, ev = run_cli(["analyze", "channels-eval", "--freq-hz", "15030000",
                                "--input", paths["sol-dut"], "--cal", cp, "--swr-limit", "3"])
            self.assertEqual(code, 0)
            g = imp.gamma_from_z(synth.rlc_z(15_030_000, **synth.SOL_DUT), 50.0)
            want = (1 + abs(g)) / (1 - abs(g))
            got = ev["result"]["channels"][0]["measurements"][0]["swr"]
            self.assertAlmostEqual(got, want, delta=1e-4)
            code, td = run_cli(["analyze", "tdr", "--input", paths["sol-dut"], "--cal", cp,
                                "--no-trace"])
            self.assertEqual((code, td["calibration"]["status"]), (0, "CALIBRATED"))
        self.assertNotIn("serial", set(sys.modules) - before)

    def test_every_output_is_offline_and_grants_nothing(self):
        code, out = run_cli(["analyze", "tdr-plan", "--points", "100"])
        self.assertEqual(code, 0)
        self.assertTrue(out["offline"])
        self.assertFalse(out["frx_sent"])
        self.assertFalse(out["transmitter_permission"])
        self.assertIn("Nothing was swept", out["result"]["notice"])

    def test_usage_errors_exit_2(self):
        for argv in (["analyze"], ["analyze", "metrics"], ["analyze", "cable", "--input", "x",
                                                            "--end", "open", "--vf", "0.6",
                                                            "--length-m", "3"]):
            with self.assertRaises(SystemExit) as cm:
                run_cli(argv)
            self.assertEqual(cm.exception.code, 2)

    def test_synth_out_of_range_refused_not_clamped(self):
        code, out = run_cli(["analyze", "synth", "--kind", "rlc", "--center-hz", "15030000",
                             "--span-hz", "29940000", "--points", "50", "--r-ohm", "50",
                             "--c-f", "1e-12"])
        self.assertEqual((code, out["reason"]), (1, "SYNTH_OUT_OF_RANGE"))


if __name__ == "__main__":
    unittest.main()
