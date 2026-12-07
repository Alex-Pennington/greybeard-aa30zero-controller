"""U06, U08, U09: cable length, velocity factor, loss and characteristic impedance
from sweeps of a disconnected cable (docs/ANALYSIS.md §5). Offline maths only.

U06 [7]: with the far end open, X crosses zero at odd quarter wavelengths; with it
shorted, at half wavelengths. Those are the low-impedance crossings, where X
rises through zero with frequency. Successive ones are spaced
df = VF c / (2 l), so l = VF c / (2 df) and VF = 2 l df / c.
The falling crossings (high impedance, at half waves for an open end and odd
quarter waves for a short) are listed but not used (inference from line theory).

U08 (inference, standard line theory, CAPABILITY_SURVEY U08): with an open or
short far end, |Gamma_in| = exp(-2 a l) on a line matched to the reference, so
the one-way loss is half the return loss: L1 = RL / 2 = -10 log10 |Gamma|.

U09, open/short method (standard line theory, inference; not a survey source):
Zoc = Z0 coth(g l), Zsc = Z0 tanh(g l), so Z0 = sqrt(Zoc Zsc) and
tanh(g l) = sqrt(Zsc / Zoc), which also gives the one-way loss a l (nepers).
U09, resistor method [7]: terminate in a non-inductive 50-100 ohm resistor and
take Z0 = sqrt(Rmax Rmin) over the sweep.
"""

import cmath
import math

from .impedance import resonances, z_from_gamma, gamma_from_z
from .sweepdata import AnalysisError, require_same_grid

C0 = 299_792_458.0                      # m/s, exact (SI definition)
DB_PER_NP = 20.0 * math.log10(math.e)
CONDITION_RATIO = 10.0                  # |Zsc/Zoc| window for the Z0 summary (inference)


def _median(v):
    s = sorted(v)
    n = len(s)
    if not n:
        return None
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def _check_pos(v, name, upper=None):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        raise AnalysisError("BAD_RANGE", f"{name} must be finite and positive")
    if upper is not None and v > upper:
        raise AnalysisError("BAD_RANGE", f"{name} must be <= {upper}")
    return float(v)


def resonance_length(freqs, xs, end, *, length_m=None, vf=None, rs=None):
    if end not in ("open", "short"):
        raise AnalysisError("BAD_INPUT", "end must be 'open' or 'short'")
    length_m = _check_pos(length_m, "length_m")
    vf = _check_pos(vf, "vf", upper=1.0)
    if length_m is not None and vf is not None:
        raise AnalysisError("BAD_INPUT", "give the length or the velocity factor, not both")
    if len(freqs) < 2:
        raise AnalysisError("EMPTY_INPUT", "need at least two points")
    crossings = resonances(freqs, xs, rs)
    low = [c for c in crossings if c["direction"] == "RISING"]
    high = [c for c in crossings if c["direction"] == "FALLING"]
    flags = []
    if not low:
        raise AnalysisError("NO_RESONANCE", "no rising X zero crossing in the sweep; sweep "
                                            "higher, or the cable is shorter than a quarter "
                                            "wave at the top frequency")
    fs = [c["frequency_hz"] for c in low]
    offset = 0.5 if end == "open" else 0.0
    if len(fs) == 1:
        modes = [0.5 if end == "open" else 1.0]
        first = fs[0] / (3.0 if end == "open" else 2.0)
        flags.append("SINGLE_CROSSING_ASSUMED_FUNDAMENTAL")
        if freqs[0] > first:
            flags.append("FUNDAMENTAL_NOT_VERIFIED")
    else:
        df0 = _median([b - a for a, b in zip(fs, fs[1:])])
        modes = [max(round(f / df0 - offset), 0 if end == "open" else 1) + offset for f in fs]
        if len(set(modes)) != len(modes):
            flags.append("MODE_AMBIGUOUS")
    df = sum(m * f for m, f in zip(modes, fs)) / sum(m * m for m in modes)
    resid = [f / df - m for f, m in zip(fs, modes)]
    if max(abs(r) for r in resid) > 0.2:
        flags.append("MODE_AMBIGUOUS")
    elec = C0 / (2.0 * df)
    out = {"end": end, "spacing_hz": df, "electrical_length_m": elec,
           "low_z_crossings": [{"frequency_hz": c["frequency_hz"], "mode_quarter_waves":
                                int(round(2 * m)), "between_hz": c["between_hz"]}
                               for c, m in zip(low, modes)],
           "high_z_crossings_hz": [c["frequency_hz"] for c in high],
           "mode_residuals": resid, "length_m": None, "velocity_factor": None,
           "input": {"length_m": length_m, "vf": vf}}
    if vf is not None:
        out["length_m"] = vf * elec
    if length_m is not None:
        out["velocity_factor"] = length_m / elec
        if out["velocity_factor"] > 1:
            flags.append("IMPLAUSIBLE_VF")
    out["flags"] = flags
    return out


def loss_from_return_loss(freqs, gammas, *, length_m=None, z0=None, line_ohm=None):
    """One-way loss per point. With line_ohm, Gamma is re-referenced to that Z0
    (from Z) before the loss is taken."""
    length_m = _check_pos(length_m, "length_m")
    if line_ohm is not None:
        _check_pos(line_ohm, "line_ohm")
        re = []
        for g in gammas:
            z = z_from_gamma(g, z0)
            re.append(1 + 0j if z is None else gamma_from_z(z, line_ohm))
        gammas = re
    rows, vals = [], []
    for f, g in zip(freqs, gammas):
        m = abs(g)
        if m == 0:
            rows.append({"frequency_hz": f, "one_way_loss_db": None, "status": "UNDEFINED"})
            continue
        l1 = -10.0 * math.log10(m)
        st = "OK" if l1 > 0 else "NON_POSITIVE_LOSS"
        row = {"frequency_hz": f, "gamma_mag": m, "one_way_loss_db": l1, "status": st}
        if length_m:
            row["db_per_m"] = l1 / length_m
        rows.append(row)
        vals.append(l1)
    if not vals:
        raise AnalysisError("EMPTY_INPUT", "no point gives a loss")
    return {"points": rows, "reference_for_loss_ohm": line_ohm if line_ohm else z0,
            "summary": {"first": rows[0], "last": rows[-1], "mean_one_way_loss_db":
                        sum(vals) / len(vals), "length_m": length_m,
                        "non_positive_points": sum(1 for r in rows
                                                   if r["status"] == "NON_POSITIVE_LOSS")}}


def z0_open_short(freqs_open, z_open, freqs_short, z_short):
    require_same_grid(freqs_open, freqs_short, "open vs short")
    rows, good, flags = [], [], []
    for f, zo, zs in zip(freqs_open, z_open, z_short):
        if zo == 0:
            rows.append({"frequency_hz": f, "status": "UNDEFINED"})
            continue
        z0 = cmath.sqrt(zo * zs)
        if z0.real < 0:
            z0 = -z0
        t = cmath.sqrt(zs / zo)
        try:
            al = abs(cmath.atanh(t).real)
            loss = al * DB_PER_NP
        except (ValueError, ZeroDivisionError):
            loss = None
        ratio = abs(zs / zo)
        cond = 1.0 / CONDITION_RATIO <= ratio <= CONDITION_RATIO
        rows.append({"frequency_hz": f, "z0_re_ohm": z0.real, "z0_im_ohm": z0.imag,
                     "one_way_loss_db": loss, "zsc_over_zoc_mag": ratio,
                     "well_conditioned": cond, "status": "OK"})
        if cond:
            good.append(rows[-1])
    use = good
    if not good:
        flags.append("NO_WELL_CONDITIONED_POINT")
        use = [r for r in rows if r["status"] == "OK"]
    if not use:
        raise AnalysisError("EMPTY_INPUT", "no point gives Z0")
    return {"method": "open/short: Z0 = sqrt(Zoc Zsc)", "points": rows,
            "summary": {"z0_re_ohm_median": _median([r["z0_re_ohm"] for r in use]),
                        "z0_im_ohm_median": _median([r["z0_im_ohm"] for r in use]),
                        "one_way_loss_db_median": _median([r["one_way_loss_db"] for r in use
                                                           if r["one_way_loss_db"] is not None]),
                        "points_used": len(use), "condition_window": [1 / CONDITION_RATIO,
                                                                      CONDITION_RATIO]},
            "flags": flags}


def z0_r_extremes(freqs, rs, xs, termination_ohm):
    termination_ohm = _check_pos(termination_ohm, "termination_ohm")
    if len(freqs) < 3:
        raise AnalysisError("EMPTY_INPUT", "need at least three points")
    flags = []
    if not 50.0 <= termination_ohm <= 100.0:
        flags.append("TERMINATION_OUTSIDE_50_100_OHM")      # the range given in [7]
    if len(resonances(freqs, xs)) < 2:
        flags.append("EXTREMES_NOT_BRACKETED")
    imax = max(range(len(rs)), key=lambda i: rs[i])
    imin = min(range(len(rs)), key=lambda i: rs[i])
    if rs[imin] <= 0:
        raise AnalysisError("BAD_INPUT", "minimum R is not positive")
    return {"method": "resistor: Z0 = sqrt(Rmax Rmin) [7]",
            "termination_ohm_stated": termination_ohm,
            "r_max": {"frequency_hz": freqs[imax], "r_ohm": rs[imax]},
            "r_min": {"frequency_hz": freqs[imin], "r_ohm": rs[imin]},
            "z0_ohm": math.sqrt(rs[imax] * rs[imin]),
            "note": "sampled extremes: the true Rmax may be higher and Rmin lower between samples",
            "flags": flags}
