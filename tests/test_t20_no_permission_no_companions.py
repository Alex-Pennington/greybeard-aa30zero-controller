"""T20 - a diagnostic result never grants transmitter permission or changes
companions (AA-18, AA-20-22). Static checks over the package source."""
import ast
import os
import unittest

from support import PKG, configured
from greybeard_aa30zero import kiosk

FORBIDDEN_MODULES = {"socket", "http", "urllib", "ftplib", "smtplib", "ssl", "asyncio",
                     "threading", "sched", "multiprocessing", "requests"}
COMPANIONS = ("sg500", "sg235", "atauto", "greybeard_ale", "ale")


def imports(path):
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), path)
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            out.add(node.module.split(".")[0])
    return out


class T20(unittest.TestCase):
    def sources(self):
        return [os.path.join(PKG, f) for f in sorted(os.listdir(PKG)) if f.endswith(".py")]

    def test_no_network_scheduler_or_companion_imports(self):
        for path in self.sources():
            mods = imports(path)
            self.assertFalse(mods & FORBIDDEN_MODULES, (path, mods & FORBIDDEN_MODULES))
            for c in COMPANIONS:
                self.assertNotIn(c, mods, path)

    def test_serial_and_subprocess_only_in_adapter(self):
        for path in self.sources():
            mods = imports(path)
            if os.path.basename(path) == "serial_adapter.py":
                self.assertIn("serial", mods)
                continue
            self.assertNotIn("serial", mods, path)
            self.assertNotIn("subprocess", mods, path)

    def test_permission_never_granted(self):
        for path in self.sources():
            with open(path, encoding="utf-8") as f:
                src = f.read()
            self.assertNotIn("transmitter_permission=True", src.replace(" ", ""), path)
            self.assertNotIn('"transmitter_permission":True', src.replace(" ", ""), path)
        sup, dev, tr, clock = configured()
        sup.measure()
        sup.run_until_idle()
        self.assertEqual(sup.state, "COMPLETE")
        self.assertFalse(sup.status()["data"]["transmitter_permission"])
        self.assertFalse(sup.export()["data"]["metadata"]["transmitter_permission"])
        out = kiosk.kiosk_sweep(center_hz=1_000_000, span_hz=200_000, points_arg=2,
                                simulate=True)
        self.assertFalse(out["validity"]["transmitter_permission"])
        self.assertEqual(out["rf_state"], "UNKNOWN")

    def test_ops_are_closed_set(self):
        from greybeard_aa30zero.jsonl import _OP_FIELDS
        self.assertEqual(set(_OP_FIELDS), {"hello", "status", "heartbeat", "configure",
                                           "measure", "cancel", "acknowledge", "export"})


if __name__ == "__main__":
    unittest.main()
