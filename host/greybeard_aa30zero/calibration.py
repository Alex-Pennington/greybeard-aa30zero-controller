"""U04: one-port short-open-load (SOL) calibration in the host (docs/ANALYSIS.md §1).

Three-term error model (CAPABILITY_SURVEY U04; the "standard three-term error
model" used by AntScope2 [18], [20] and [23]):

    Gm = e00 + e01e10 * Ga / (1 - e11 * Ga)

Gm is the raw reflection coefficient, Ga the actual one at the reference plane.
Rearranged, it is linear in (e00, e11, D) with D = e00*e11 - e01e10:

    e00 + (Ga*Gm) * e11 - Ga * D = Gm

Three standards of known Ga give a 3x3 complex system per frequency, solved
here by Cramer's rule. The inverse is

    Ga = (Gm - e00) / (e01e10 + e11 * (Gm - e00))

Raw Gm is computed from the analyzer's R and X against `raw_reference_ohm`.
Any positive value gives the same corrected result, because Z -> Gamma is a
bilinear map and the error model absorbs it (inference from the algebra; the
round-trip tests check it). The analyzer's own reference is NOT DETERMINABLE
(BENCH_RECORD BR-2026-12-07-03).

Rules (brief, CAPABILITY_SURVEY U04):
- the three standard sweeps must have an identical integer-Hz grid;
- a DUT point is corrected only at a frequency present in the calibration,
  exactly; a DUT with any uncovered frequency is refused, never extrapolated or
  interpolated;
- a corrected |Gamma| > 1 is reported and flagged, never pulled back [20];
- a near-singular system is refused (SINGULAR_CALIBRATION).
"""

import math

from .sweepdata import AnalysisError, provenance_summary, require_same_grid
from .impedance import gamma_from_z

SCHEMA = "greybeard-aa30zero/sol-calibration/1"
SINGULAR_REL = 1e-9          # |det| below this times the row-norm product is singular
MIN_TRACKING = 1e-9          # |e01e10| below this cannot be inverted


def ideal_standards(load_ohm, z0):
    """Actual Gamma of ideal open, ideal short and a resistive load of load_ohm."""
    return 1 + 0j, -1 + 0j, complex(gamma_from_z(complex(load_ohm, 0.0), z0))


def _det3(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def solve_terms(gm, ga):
    """gm, ga: three measured and three actual Gammas. Returns (e00, e11, e01e10)."""
    rows = [[1 + 0j, ga[i] * gm[i], -ga[i]] for i in range(3)]
    rhs = [gm[i] for i in range(3)]
    det = _det3(rows)
    scale = 1.0
    for r in rows:
        scale *= math.sqrt(sum(abs(v) ** 2 for v in r))
    if not math.isfinite(abs(det)) or abs(det) <= SINGULAR_REL * scale:
        raise AnalysisError("SINGULAR_CALIBRATION",
                            "the standards do not determine the error terms "
                            "(two standards measure or are defined alike)")
    sol = []
    for c in range(3):
        m = [list(r) for r in rows]
        for i in range(3):
            m[i][c] = rhs[i]
        sol.append(_det3(m) / det)
    e00, e11, d = sol
    tracking = e00 * e11 - d
    if abs(tracking) <= MIN_TRACKING:
        raise AnalysisError("SINGULAR_CALIBRATION", "reflection tracking e01e10 is zero")
    return e00, e11, tracking


def forward(ga, e00, e11, e01e10):
    """The error model itself: actual -> measured. Used by fixtures and tests."""
    return e00 + e01e10 * ga / (1 - e11 * ga)


def correct(gm, e00, e11, e01e10):
    """Measured -> actual. None when the denominator vanishes."""
    num = gm - e00
    den = e01e10 + e11 * num
    if den == 0:
        return None
    return num / den


def _cpx(v):
    return [v.real, v.imag]


def _uncpx(v, what):
    if (not isinstance(v, list) or len(v) != 2
            or any(isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t)
                   for t in v)):
        raise AnalysisError("BAD_CALIBRATION", f"{what} is not a finite [re, im] pair")
    return complex(v[0], v[1])


def _check_standard(sweep, role):
    if sweep.calibration != "UNCALIBRATED":
        raise AnalysisError("BAD_INPUT", f"{role} standard sweep is already {sweep.calibration}")


def build(open_sweep, short_sweep, load_sweep, *, plane, load_ohm=None, reference_ohm=50.0,
          raw_reference_ohm=50.0, created_utc=None):
    """Error terms at every frequency of the standards' common grid."""
    if not isinstance(plane, str) or not plane.strip():
        raise AnalysisError("BAD_INPUT", "the reference plane must be named (e.g. 'end of the "
                                         "kiosk test lead, SMA male')")
    for v, what in ((reference_ohm, "reference_ohm"), (raw_reference_ohm, "raw_reference_ohm")):
        if not (isinstance(v, (int, float)) and math.isfinite(v) and v > 0):
            raise AnalysisError("BAD_INPUT", f"{what} must be finite and positive")
    load_model = "ideal"
    if load_ohm is None:
        load_ohm = float(reference_ohm)
    else:
        if not (isinstance(load_ohm, (int, float)) and math.isfinite(load_ohm) and load_ohm > 0):
            raise AnalysisError("BAD_INPUT", "load_ohm must be finite and positive")
        load_model = "resistor of stated value"
    for s, role in ((open_sweep, "open"), (short_sweep, "short"), (load_sweep, "load")):
        _check_standard(s, role)
    require_same_grid(open_sweep.freqs_hz, short_sweep.freqs_hz, "open vs short")
    require_same_grid(open_sweep.freqs_hz, load_sweep.freqs_hz, "open vs load")
    sims = {open_sweep.simulated, short_sweep.simulated, load_sweep.simulated}
    if len(sims) != 1:
        raise AnalysisError("MIXED_PROVENANCE", "standards mix simulated and real sweeps")
    profiles = {s.provenance.get("profile_id") for s in (open_sweep, short_sweep, load_sweep)}
    if len(profiles) != 1:
        raise AnalysisError("MIXED_PROVENANCE", f"standards come from different profiles {profiles}")
    ga = ideal_standards(load_ohm, reference_ohm)
    terms = []
    for i, f in enumerate(open_sweep.freqs_hz):
        gm = [gamma_from_z(s.z[i], raw_reference_ohm)
              for s in (open_sweep, short_sweep, load_sweep)]
        try:
            e00, e11, t = solve_terms(gm, ga)
        except AnalysisError as e:
            raise AnalysisError(e.reason, f"at {f} Hz: {e.detail}")
        terms.append({"frequency_hz": f, "e00": _cpx(e00), "e11": _cpx(e11),
                      "e01e10": _cpx(t)})
    return {
        "schema": SCHEMA,
        "created_utc": created_utc,
        "method": "one-port three-term SOL (CAPABILITY_SURVEY U04)",
        "reference_plane": plane.strip(),
        "reference_ohm": float(reference_ohm),
        "raw_reference_ohm": float(raw_reference_ohm),
        "standards": {
            "open": {"model": "ideal", "gamma": [1.0, 0.0]},
            "short": {"model": "ideal", "gamma": [-1.0, 0.0]},
            "load": {"model": load_model, "resistance_ohm": float(load_ohm),
                     "gamma": _cpx(ga[2])},
        },
        "sources": {"open": provenance_summary(open_sweep),
                    "short": provenance_summary(short_sweep),
                    "load": provenance_summary(load_sweep)},
        "simulated": sims.pop(),
        "profile_id": profiles.pop(),
        "frequencies_hz": list(open_sweep.freqs_hz),
        "terms": terms,
        "limits": ("Ideal standards: no open capacitance, short inductance or offset delay is "
                   "modelled. Valid only at the listed frequencies, for the same analyzer, "
                   "lead and adapters, at the named plane. Never extrapolated."),
    }


class Terms:
    """A validated calibration file: frequency -> (e00, e11, e01e10)."""

    def __init__(self, d):
        if not isinstance(d, dict) or d.get("schema") != SCHEMA:
            raise AnalysisError("BAD_CALIBRATION", f"not a {SCHEMA} file")
        for k in ("reference_ohm", "raw_reference_ohm"):
            v = d.get(k)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) \
                    or v <= 0:
                raise AnalysisError("BAD_CALIBRATION", f"{k} is not finite and positive")
        if not isinstance(d.get("reference_plane"), str) or not d["reference_plane"].strip():
            raise AnalysisError("BAD_CALIBRATION", "reference_plane is missing")
        terms = d.get("terms")
        if not isinstance(terms, list) or not terms:
            raise AnalysisError("BAD_CALIBRATION", "no error terms")
        self.by_hz = {}
        last = 0
        for i, t in enumerate(terms):
            f = t.get("frequency_hz") if isinstance(t, dict) else None
            if isinstance(f, bool) or not isinstance(f, int) or f <= last:
                raise AnalysisError("BAD_CALIBRATION", f"term {i}: frequency not strictly increasing")
            last = f
            e00 = _uncpx(t.get("e00"), f"term {i} e00")
            e11 = _uncpx(t.get("e11"), f"term {i} e11")
            tr = _uncpx(t.get("e01e10"), f"term {i} e01e10")
            if abs(tr) <= MIN_TRACKING:
                raise AnalysisError("SINGULAR_CALIBRATION", f"term {i}: e01e10 is zero")
            self.by_hz[f] = (e00, e11, tr)
        if d.get("frequencies_hz") != list(self.by_hz):
            raise AnalysisError("BAD_CALIBRATION", "frequencies_hz does not match the terms")
        self.reference_ohm = float(d["reference_ohm"])
        self.raw_reference_ohm = float(d["raw_reference_ohm"])
        self.simulated = bool(d.get("simulated"))
        self.profile_id = d.get("profile_id")
        self.doc = d

    def summary(self, sha256=None, source=None):
        return {"source": source, "sha256": sha256, "reference_plane": self.doc["reference_plane"],
                "created_utc": self.doc.get("created_utc"), "standards": self.doc.get("standards"),
                "reference_ohm": self.reference_ohm, "points": len(self.by_hz),
                "start_hz": min(self.by_hz), "end_hz": max(self.by_hz),
                "simulated": self.simulated, "profile_id": self.profile_id}


def apply(terms, sweep):
    """Corrected Gammas for every DUT point, or refuse."""
    if sweep.calibration != "UNCALIBRATED":
        raise AnalysisError("BAD_INPUT", f"the DUT sweep is already {sweep.calibration}")
    if sweep.simulated != terms.simulated:
        raise AnalysisError("MIXED_PROVENANCE",
                            "calibration and DUT differ in simulated/real provenance")
    if terms.profile_id != sweep.provenance.get("profile_id"):
        raise AnalysisError("MIXED_PROVENANCE",
                            f"calibration profile {terms.profile_id!r} differs from the DUT's "
                            f"{sweep.provenance.get('profile_id')!r}")
    missing = [f for f in sweep.freqs_hz if f not in terms.by_hz]
    if missing:
        raise AnalysisError("FREQUENCY_NOT_COVERED",
                            f"{len(missing)} of {sweep.n} DUT frequencies have no error terms "
                            f"(first {missing[0]} Hz); exact match required, no extrapolation")
    out = []
    for f, z in zip(sweep.freqs_hz, sweep.z):
        gm = gamma_from_z(z, terms.raw_reference_ohm)
        ga = correct(gm, *terms.by_hz[f])
        if ga is None:
            raise AnalysisError("SINGULAR_CALIBRATION", f"correction undefined at {f} Hz")
        out.append(ga)
    return out
