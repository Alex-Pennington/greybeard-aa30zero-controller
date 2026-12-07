"""U05: baseline capture and point-by-point comparison (docs/ANALYSIS.md §4).

A baseline is the verbatim native record lines of one COMPLETE sweep plus its
provenance. Nothing is resampled. Comparison needs the identical integer-Hz grid
(no interpolation) and the same simulated/real provenance and profile.

Per point: dR, dX, d|Gamma|, |Gamma_new - Gamma_base| (the distance on the Smith
chart), dSWR and dRL. A point is flagged when |dGamma| exceeds the caller's
tolerance, and optionally when |dR|, |dX| or |dSWR| exceed theirs. No default
tolerance is supplied: this unit's repeatability is NOT DETERMINABLE
(CAPABILITY_SURVEY ND-14), so the threshold is the operator's choice, recorded
in the output.

Stored sweeps of real antennas are private station data and stay out of Git
(CAPABILITY_SURVEY U05, AGENTS.md:8).
"""

import math

from .impedance import point
from .records import RecordError, parse_record
from .sweepdata import AnalysisError, provenance_summary, require_same_grid, sweep_from_points

SCHEMA = "greybeard-aa30zero/baseline/1"


def make(sweep, *, label, created_utc=None):
    if not isinstance(label, str) or not label.strip():
        raise AnalysisError("BAD_INPUT", "a baseline needs a label")
    if not all(sweep.raw_lines):
        raise AnalysisError("BAD_INPUT", "a baseline needs the verbatim record lines")
    return {"schema": SCHEMA, "label": label.strip(), "created_utc": created_utc,
            "source": provenance_summary(sweep),
            "provenance": {k: sweep.provenance.get(k) for k in
                           ("simulated", "synthetic", "calibration", "reference_ohm",
                            "profile_id", "utc")},
            "records": list(sweep.raw_lines)}


def load(d):
    if not isinstance(d, dict) or d.get("schema") != SCHEMA:
        raise AnalysisError("BAD_BASELINE", f"not a {SCHEMA} file")
    lines = d.get("records")
    if not isinstance(lines, list) or not lines:
        raise AnalysisError("EMPTY_INPUT", "the baseline has no records")
    pts = []
    for i, ln in enumerate(lines):
        if not isinstance(ln, str):
            raise AnalysisError("BAD_BASELINE", f"record {i} is not a string")
        try:
            rec = parse_record(ln)
        except RecordError as e:
            raise AnalysisError("BAD_RECORD", f"baseline record {i}: {e.detail}")
        pts.append((rec.frequency_hz, float(rec.resistance), float(rec.reactance)))
    prov = dict(d.get("provenance") or {})
    prov["source"] = f"baseline:{d.get('label')}"
    return sweep_from_points(pts, prov, lines)


def _pos_or_none(v, name):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
        raise AnalysisError("BAD_RANGE", f"{name} must be a finite number >= 0")
    return float(v)


def _d(a, b):
    return None if a is None or b is None else b - a


def compare(base, base_gammas, new, new_gammas, z0, *, tol_gamma, tol_r=None, tol_x=None,
            tol_swr=None):
    tol_gamma = _pos_or_none(tol_gamma, "tol_gamma")
    if tol_gamma is None:
        raise AnalysisError("BAD_RANGE", "tol_gamma is required (no default: repeatability "
                                         "is NOT DETERMINABLE, CAPABILITY_SURVEY ND-14)")
    tol_r, tol_x, tol_swr = (_pos_or_none(tol_r, "tol_r"), _pos_or_none(tol_x, "tol_x"),
                             _pos_or_none(tol_swr, "tol_swr"))
    require_same_grid(base.freqs_hz, new.freqs_hz, "baseline vs sweep")
    if bool(base.provenance.get("simulated")) != new.simulated:
        raise AnalysisError("MIXED_PROVENANCE", "baseline and sweep differ in simulated/real")
    if base.provenance.get("profile_id") != new.provenance.get("profile_id"):
        raise AnalysisError("MIXED_PROVENANCE", "baseline and sweep come from different profiles")
    rows, flagged = [], 0
    max_dg = 0.0
    for f, gb, gn in zip(new.freqs_hz, base_gammas, new_gammas):
        pb, pn = point(f, z0, gamma=gb), point(f, z0, gamma=gn)
        dg = abs(gn - gb)
        max_dg = max(max_dg, dg)
        row = {"frequency_hz": f, "d_gamma": dg,
               "d_gamma_mag": pn["gamma_mag"] - pb["gamma_mag"],
               "d_r_ohm": _d(pb["r_ohm"], pn["r_ohm"]), "d_x_ohm": _d(pb["x_ohm"], pn["x_ohm"]),
               "d_swr": _d(pb["swr"], pn["swr"]),
               "d_return_loss_db": _d(pb["return_loss_db"], pn["return_loss_db"]),
               "base": {"r_ohm": pb["r_ohm"], "x_ohm": pb["x_ohm"], "swr": pb["swr"]},
               "new": {"r_ohm": pn["r_ohm"], "x_ohm": pn["x_ohm"], "swr": pn["swr"]}}
        flags = []
        if dg > tol_gamma:
            flags.append("D_GAMMA")
        for key, tol, name in (("d_r_ohm", tol_r, "D_R"), ("d_x_ohm", tol_x, "D_X"),
                               ("d_swr", tol_swr, "D_SWR")):
            if tol is not None:
                if row[key] is None:
                    flags.append(name + "_UNDEFINED")
                elif abs(row[key]) > tol:
                    flags.append(name)
        row["flags"] = flags
        flagged += bool(flags)
        rows.append(row)
    return {"tolerances": {"d_gamma": tol_gamma, "d_r_ohm": tol_r, "d_x_ohm": tol_x,
                           "d_swr": tol_swr},
            "points": rows,
            "summary": {"points": len(rows), "flagged_points": flagged,
                        "max_d_gamma": max_dg,
                        "verdict": "CHANGED" if flagged else "WITHIN_TOLERANCE"}}
