"""CSV and metadata-JSON export (SPEC AA-16, AA-17; PROTOCOL.md:15).

CSV columns are PROTOCOL.md's list, plus three label columns (`simulated`,
`completion`, `calibration`) so a CSV file read on its own still says whether
it is simulated, partial or uncalibrated. Undefined values are blank, with the
status in `validity`/`reason`. JSON never carries NaN or Infinity.

Calibration is never invented: it is UNCALIBRATED unless the caller supplies
a calibration record.
"""

import csv
import io
import json
from dataclasses import dataclass, asdict

from . import SCHEMA_VERSION
from .metrics import compute
from .transaction import RF_NOTICE

CSV_FIELDS = ["frequency_hz", "raw_frequency_mhz", "resistance_ohm", "reactance_ohm",
              "reference_ohm", "z_mag_ohm", "phase_deg", "gamma_mag", "swr",
              "return_loss_db", "validity", "reason",
              "simulated", "completion", "calibration"]


@dataclass(frozen=True)
class Calibration:
    status: str = "UNCALIBRATED"
    plane: object = None
    adapters: object = None
    uncertainty: object = None
    source: object = None

    def as_dict(self):
        return asdict(self)


UNCALIBRATED = Calibration()


def record_rows(result, reference_ohm):
    rows = []
    for rec in result.records:
        m = compute(rec.resistance, rec.reactance, reference_ohm)
        rows.append({"record": rec.as_dict(), "metrics": m})
    return rows


def _num(v):
    return "" if v is None else repr(float(v))


def to_csv(result, reference_ohm, calibration=UNCALIBRATED):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, lineterminator="\n")
    w.writeheader()
    for row in record_rows(result, reference_ohm):
        rec, m = row["record"], row["metrics"]
        w.writerow({
            "frequency_hz": rec["frequency_hz"],
            "raw_frequency_mhz": rec["raw_frequency_mhz"],
            "resistance_ohm": rec["resistance_ohm"],
            "reactance_ohm": rec["reactance_ohm"],
            "reference_ohm": _num(m["reference_ohm"]),
            "z_mag_ohm": _num(m["z_mag_ohm"]),
            "phase_deg": _num(m["phase_deg"]),
            "gamma_mag": _num(m["gamma_mag"]),
            "swr": _num(m["swr"]),
            "return_loss_db": _num(m["return_loss_db"]),
            "validity": m["validity"],
            "reason": ";".join([m["reason"], f"swr={m['swr_status']}",
                                f"return_loss={m['return_loss_status']}"]),
            "simulated": "true" if result.simulated else "false",
            "completion": result.status,
            "calibration": calibration.status,
        })
    return buf.getvalue()


def from_csv(text):
    return list(csv.DictReader(io.StringIO(text)))


def metadata(result, reference_ohm, profile, *, session_id=None, context=None,
             calibration=UNCALIBRATED, utc_time=None):
    return {
        "schema": f"greybeard-aa30zero/sweep-metadata/{SCHEMA_VERSION}",
        "sweep_id": result.sweep_id,
        "session_id": session_id,
        "time": {"monotonic_start_s": result.started_s, "monotonic_end_s": result.ended_s,
                 "utc": utc_time},
        "profile": profile.summary(),
        "simulated": result.simulated,
        "completion": result.status,
        "complete": result.status == "COMPLETE",
        "partial": result.status == "PARTIAL",
        "quarantined": result.quarantined,
        "reason": result.reason,
        "detail": result.detail,
        "counts": {"expected": result.expected_count, "received": len(result.records)},
        "request": result.request.as_dict() if result.request else None,
        "reference_ohm": reference_ohm,
        "calibration": calibration.as_dict(),
        "calibrated": calibration.status == "CALIBRATED",
        "context": context or {},
        "frx_sent": result.frx_sent,
        "rf_state": "UNKNOWN",
        "rf_notice": RF_NOTICE if result.frx_sent else None,
        "transmitter_permission": False,
    }


def dumps(obj):
    """JSON without NaN/Infinity (raises ValueError if any slipped through)."""
    return json.dumps(obj, allow_nan=False, sort_keys=True)
