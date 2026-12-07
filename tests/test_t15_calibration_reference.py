"""T15 - calibrated vs uncalibrated metadata and alternate reference (AA-16, AA-17)."""
import unittest

from support import configured, BENCH_FW150
from greybeard_aa30zero.analyzer import resistive
from greybeard_aa30zero.export import Calibration, from_csv, metadata, to_csv


class T15(unittest.TestCase):
    def test_default_is_uncalibrated(self):
        sup, dev, tr, clock = configured()
        sup.measure()
        sup.run_until_idle()
        meta = sup.export()["data"]["metadata"]
        self.assertFalse(meta["calibrated"])
        self.assertEqual(meta["calibration"]["status"], "UNCALIBRATED")
        self.assertIsNone(meta["calibration"]["plane"])
        self.assertIsNone(meta["calibration"]["uncertainty"])
        rows = from_csv(sup.export()["data"]["csv"])
        self.assertTrue(all(r["calibration"] == "UNCALIBRATED" for r in rows))

    def test_supplied_calibration_recorded_verbatim(self):
        sup, dev, tr, clock = configured()
        sup.measure()
        sup.run_until_idle()
        cal = Calibration(status="CALIBRATED", plane="SMA at analyzer", adapters=[],
                          uncertainty="synthetic test value", source="test fixture")
        meta = metadata(sup.last_result, 50.0, sup.profile, calibration=cal)
        self.assertTrue(meta["calibrated"])
        self.assertEqual(meta["calibration"]["plane"], "SMA at analyzer")
        rows = from_csv(to_csv(sup.last_result, 50.0, cal))
        self.assertTrue(all(r["calibration"] == "CALIBRATED" for r in rows))

    def test_alternate_reference(self):
        sup, dev, tr, clock = configured(z0=75.0, load=resistive(75.0))
        sup.measure()
        sup.run_until_idle()
        d = sup.export()["data"]
        self.assertEqual(d["metadata"]["reference_ohm"], 75.0)
        for row in d["records"]:
            self.assertEqual(row["metrics"]["reference_ohm"], 75.0)
            self.assertEqual(row["metrics"]["swr"], 1.0)
        for row in from_csv(d["csv"]):
            self.assertEqual(float(row["reference_ohm"]), 75.0)
        # same raw data, 50-ohm reference: SWR 1.5
        rows = from_csv(to_csv(sup.last_result, 50.0))
        self.assertAlmostEqual(float(rows[0]["swr"]), 1.5, places=12)

    def test_metadata_records_firmware_profile(self):
        sup, dev, tr, clock = configured(profile=BENCH_FW150, center=14_500_000, span=1_000_000)
        sup.measure()
        sup.run_until_idle()
        meta = sup.export()["data"]["metadata"]
        self.assertEqual(meta["profile"]["expected_ver"], "AA-30 ZERO 150")
        self.assertFalse(meta["profile"]["hardware_verified"])


if __name__ == "__main__":
    unittest.main()
