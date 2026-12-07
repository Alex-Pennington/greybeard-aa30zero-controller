"""Load a saved sweep for offline analysis (docs/ANALYSIS.md).

Inputs are files a person already saved: the kiosk `sweep` JSON
(`greybeard-aa30zero/kiosk-sweep/1`), a labelled synthetic sweep from
`analyze synth` (`greybeard-aa30zero/synthetic-sweep/1`), or the export CSV
(export.CSV_FIELDS). Nothing here opens a port or starts a sweep.

Every record is re-parsed through the strict native parser (records.parse_record),
so a hand-edited file cannot carry a value the sweep path would have refused.
Only COMPLETE, unquarantined sweeps are accepted: a partial sweep is evidence of a
failed run, not data to analyse (AGENTS.md:7, SPEC AA-13).
"""

import csv
import hashlib
import io
import json
import math
from dataclasses import dataclass, field

from .records import RecordError, parse_record

MAX_POINTS = 1001                    # profiles.Profile.max_points
MAX_FILE_BYTES = 32 * 1024 * 1024
KIOSK_SCHEMA = "greybeard-aa30zero/kiosk-sweep/1"
SYNTH_SCHEMA = "greybeard-aa30zero/synthetic-sweep/1"
SWEEP_SCHEMAS = (KIOSK_SCHEMA, SYNTH_SCHEMA)
CSV_REQUIRED = ("frequency_hz", "raw_frequency_mhz", "resistance_ohm", "reactance_ohm",
                "reference_ohm", "simulated", "completion", "calibration")


class AnalysisError(Exception):
    """An analysis refusal. `reason` is a short code, `detail` says why."""

    def __init__(self, reason, detail):
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


@dataclass(frozen=True)
class Sweep:
    freqs_hz: tuple
    z: tuple                      # complex impedance per point, ohm
    raw_lines: tuple
    provenance: dict = field(default_factory=dict)

    @property
    def n(self):
        return len(self.freqs_hz)

    @property
    def simulated(self):
        return bool(self.provenance.get("simulated"))

    @property
    def calibration(self):
        return self.provenance.get("calibration", "UNCALIBRATED")


def _finite(v, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise AnalysisError("BAD_INPUT", f"{what} is not a number")
    v = float(v)
    if not math.isfinite(v):
        raise AnalysisError("BAD_INPUT", f"{what} is not finite")
    return v


def sweep_from_points(points, provenance=None, raw_lines=None):
    """points: iterable of (frequency_hz int, r ohm, x ohm). Validates order and bounds."""
    pts = list(points)
    if not pts:
        raise AnalysisError("EMPTY_INPUT", "the sweep has no records")
    if len(pts) > MAX_POINTS:
        raise AnalysisError("BAD_INPUT", f"{len(pts)} points exceeds the bound {MAX_POINTS}")
    freqs, zs = [], []
    for i, p in enumerate(pts):
        if len(p) != 3:
            raise AnalysisError("BAD_INPUT", f"point {i} is not (frequency_hz, r, x)")
        hz, r, x = p
        if isinstance(hz, bool) or not isinstance(hz, int) or hz <= 0:
            raise AnalysisError("BAD_INPUT", f"point {i} frequency is not a positive integer Hz")
        r = _finite(r, f"point {i} resistance")
        x = _finite(x, f"point {i} reactance")
        if freqs and hz <= freqs[-1]:
            raise AnalysisError("BAD_INPUT",
                                f"frequencies are not strictly increasing at point {i} ({hz} Hz)")
        freqs.append(hz)
        zs.append(complex(r, x))
    prov = {"simulated": False, "calibration": "UNCALIBRATED"}
    prov.update(provenance or {})
    lines = tuple(raw_lines) if raw_lines is not None else tuple("" for _ in freqs)
    return Sweep(tuple(freqs), tuple(zs), lines, prov)


def _reject_constant(name):
    raise AnalysisError("BAD_INPUT", f"JSON constant {name} is not allowed")


def _records_to_points(rows, where):
    pts, lines = [], []
    for i, (raw_line, freq_field) in enumerate(rows):
        try:
            rec = parse_record(raw_line)
        except RecordError as e:
            raise AnalysisError("BAD_RECORD", f"{where} record {i}: {e.detail}")
        if freq_field is not None and str(rec.frequency_hz) != str(freq_field).strip():
            raise AnalysisError("BAD_RECORD",
                                f"{where} record {i}: frequency_hz {freq_field!r} does not match "
                                f"the raw line ({rec.frequency_hz})")
        pts.append((rec.frequency_hz, float(rec.resistance), float(rec.reactance)))
        lines.append(raw_line)
    return pts, lines


def _from_json(d, name, digest):
    if not isinstance(d, dict):
        raise AnalysisError("BAD_INPUT", f"{name}: top level is not an object")
    schema = d.get("schema")
    if schema not in SWEEP_SCHEMAS:
        raise AnalysisError("BAD_INPUT", f"{name}: schema {schema!r} is not a sweep result "
                                         f"({', '.join(SWEEP_SCHEMAS)})")
    status = d.get("status")
    if status != "COMPLETE":
        raise AnalysisError("INPUT_NOT_COMPLETE",
                            f"{name}: status {status!r}; only a COMPLETE sweep is analysed")
    validity = d.get("validity") or {}
    if validity.get("quarantined"):
        raise AnalysisError("INPUT_NOT_COMPLETE", f"{name}: the sweep is quarantined")
    rows = []
    for i, row in enumerate(d.get("records") or []):
        rec = row.get("record") if isinstance(row, dict) else None
        if not isinstance(rec, dict) or not isinstance(rec.get("raw_line"), str):
            raise AnalysisError("BAD_INPUT", f"{name}: record {i} has no raw_line")
        rows.append((rec["raw_line"], rec.get("frequency_hz")))
    pts, lines = _records_to_points(rows, name)
    z0 = validity.get("reference_ohm", (d.get("request") or {}).get("reference_ohm"))
    prov = {
        "source": name, "sha256": digest, "format": "json", "schema": schema,
        "simulated": bool(d.get("simulated", validity.get("simulated", True))),
        "synthetic": schema == SYNTH_SCHEMA,
        "completion": status,
        "calibration": validity.get("calibration", "UNCALIBRATED"),
        "reference_ohm": z0,
        "profile_id": (d.get("profile") or {}).get("profile_id"),
        "request": d.get("request"),
        "utc": ((d.get("metadata") or {}).get("time") or {}).get("utc"),
    }
    if schema == SYNTH_SCHEMA:
        prov["model"] = d.get("model")
    return sweep_from_points(pts, prov, lines)


def _from_csv(text, name, digest):
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in CSV_REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        raise AnalysisError("BAD_INPUT", f"{name}: CSV lacks columns {missing}")
    rows = list(reader)
    if len(rows) > MAX_POINTS:
        raise AnalysisError("BAD_INPUT", f"{name}: {len(rows)} rows exceeds the bound {MAX_POINTS}")
    labels = {}
    for col in ("simulated", "completion", "calibration", "reference_ohm"):
        vals = {r[col] for r in rows}
        if len(vals) > 1:
            raise AnalysisError("BAD_INPUT", f"{name}: column {col} is not constant ({sorted(vals)})")
        labels[col] = vals.pop() if vals else None
    if rows and labels["completion"] != "COMPLETE":
        raise AnalysisError("INPUT_NOT_COMPLETE",
                            f"{name}: completion {labels['completion']!r}; only a COMPLETE sweep "
                            "is analysed")
    raw = [(f"{r['raw_frequency_mhz']},{r['resistance_ohm']},{r['reactance_ohm']}",
            r["frequency_hz"]) for r in rows]
    pts, lines = _records_to_points(raw, name)
    try:
        z0 = float(labels["reference_ohm"]) if labels["reference_ohm"] else None
    except ValueError:
        raise AnalysisError("BAD_INPUT", f"{name}: reference_ohm is not a number")
    prov = {"source": name, "sha256": digest, "format": "csv", "schema": None,
            "simulated": labels["simulated"] != "false", "synthetic": False,
            "completion": labels["completion"], "calibration": labels["calibration"],
            "reference_ohm": z0, "profile_id": None, "request": None, "utc": None}
    return sweep_from_points(pts, prov, lines)


def parse_sweep_bytes(data, name="<input>"):
    if len(data) > MAX_FILE_BYTES:
        raise AnalysisError("BAD_INPUT", f"{name}: larger than {MAX_FILE_BYTES} bytes")
    digest = hashlib.sha256(data).hexdigest()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise AnalysisError("BAD_INPUT", f"{name}: not UTF-8 text")
    if text.lstrip().startswith("{"):
        try:
            d = json.loads(text, parse_constant=_reject_constant)
        except json.JSONDecodeError as e:
            raise AnalysisError("BAD_INPUT", f"{name}: not valid JSON ({e.msg})")
        return _from_json(d, name, digest)
    return _from_csv(text, name, digest)


def read_bounded(path):
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_FILE_BYTES + 1)
    except OSError as e:
        raise AnalysisError("BAD_INPUT", f"{path}: {e.strerror}")
    return data


def load_sweep(path):
    return parse_sweep_bytes(read_bounded(path), path)


def provenance_summary(sweep):
    keys = ("source", "sha256", "format", "schema", "simulated", "synthetic", "completion",
            "calibration", "reference_ohm", "profile_id", "utc")
    out = {k: sweep.provenance.get(k) for k in keys}
    out["points"] = sweep.n
    if sweep.n:
        out["start_hz"], out["end_hz"] = sweep.freqs_hz[0], sweep.freqs_hz[-1]
    return out


def require_same_grid(a, b, what):
    """Exact integer-Hz equality of two frequency grids, or refuse."""
    if tuple(a) != tuple(b):
        raise AnalysisError("FREQUENCY_MISMATCH",
                            f"{what}: frequency grids differ (exact integer-Hz match required; "
                            f"{len(a)} vs {len(b)} points)")
