"""T16 - CSV/JSON roundtrip with partial, invalid and simulated flags (AA-13, AA-17)."""
import json
import unittest

from support import SIM_N_PLUS_1, configured, one_sweep
from greybeard_aa30zero.export import CSV_FIELDS, dumps, from_csv, metadata, to_csv


class T16(unittest.TestCase):
    def test_complete_roundtrip(self):
        sup, dev, tr, clock = configured()
        sup.measure()
        sup.run_until_idle()
        d = sup.export()["data"]
        meta = json.loads(dumps(d["metadata"]))
        self.assertEqual(meta, d["metadata"])
        self.assertTrue(meta["simulated"])
        self.assertEqual(meta["completion"], "COMPLETE")
        self.assertFalse(meta["quarantined"])
        self.assertEqual(meta["counts"], {"expected": 3, "received": 3})
        self.assertEqual(meta["rf_state"], "UNKNOWN")
        self.assertFalse(meta["transmitter_permission"])
        rows = from_csv(d["csv"])
        self.assertEqual(list(rows[0].keys()), CSV_FIELDS)
        self.assertEqual(len(rows), 3)
        for row, rec in zip(rows, sup.last_result.records):
            self.assertEqual(row["raw_frequency_mhz"], rec.raw_frequency_mhz)
            self.assertEqual(row["resistance_ohm"], rec.raw_resistance)
            self.assertEqual(row["reactance_ohm"], rec.raw_reactance)
            self.assertEqual(int(row["frequency_hz"]), rec.frequency_hz)
            self.assertEqual(row["simulated"], "true")
            self.assertEqual(row["completion"], "COMPLETE")
            self.assertEqual(row["return_loss_db"], "")          # infinite -> blank
            self.assertIn("return_loss=INFINITE", row["reason"])

    def test_partial_labelled(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 200_000, 10, frx_hook=lambda ls: ls[:4])
        meta = json.loads(dumps(metadata(res, 50.0, SIM_N_PLUS_1)))
        self.assertEqual(meta["completion"], "PARTIAL")
        self.assertTrue(meta["partial"])
        self.assertTrue(meta["quarantined"])
        self.assertEqual(meta["counts"], {"expected": 11, "received": 4})
        self.assertIn("RF state UNKNOWN", meta["rf_notice"])
        rows = from_csv(to_csv(res, 50.0))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r["completion"] == "PARTIAL" for r in rows))

    def test_invalid_labelled(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 200_000, 2,
                                 frx_hook=lambda ls: [ls[0], "garbage", ls[1]])
        meta = metadata(res, 50.0, SIM_N_PLUS_1)
        self.assertEqual(meta["completion"], "INVALID")
        self.assertTrue(meta["quarantined"])
        self.assertEqual(meta["reason"], "BAD_RECORD")
        rows = from_csv(to_csv(res, 50.0))
        self.assertEqual([r["completion"] for r in rows], ["INVALID"])

    def test_record_validity_flags_in_csv(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, 1_000_000, 200_000, 2,
                                 frx_hook=lambda ls: ["0.900000,0,10", "1.000000,10000,0",
                                                      "1.100000,50,0"])
        rows = from_csv(to_csv(res, 50.0))
        self.assertEqual(rows[0]["swr"], "")
        self.assertIn("swr=INFINITE", rows[0]["reason"])
        self.assertEqual(rows[1]["validity"], "FLAGGED")
        self.assertAlmostEqual(float(rows[1]["swr"]), 200.0, places=9)
        self.assertEqual(rows[2]["validity"], "VALID")

    def test_real_flag_false_when_not_simulated(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1)
        res.simulated = False
        self.assertFalse(metadata(res, 50.0, SIM_N_PLUS_1)["simulated"])
        self.assertTrue(all(r["simulated"] == "false" for r in from_csv(to_csv(res, 50.0))))


if __name__ == "__main__":
    unittest.main()
