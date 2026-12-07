"""U01/U03: per-point one-port quantities and sweep summaries (docs/ANALYSIS.md §2).

Everything is computed from the reflection coefficient Gamma against an explicit
reference Z0, so the same code serves raw records (Gamma from Z) and calibrated
data (Gamma from the SOL correction, where Z may be infinite).

  Gamma = (Z - Z0) / (Z + Z0)            Z = Z0 (1 + Gamma) / (1 - Gamma)
  SWR = (1 + |G|) / (1 - |G|), |G| < 1   RL = -20 log10 |G|
  Rp = (R^2 + X^2) / R                   Xp = (R^2 + X^2) / X
  L = X / (2 pi f) for X > 0             C = -1 / (2 pi f X) for X < 0
  Smith chart point = (Re Gamma, Im Gamma); normalised z = Z / Z0

Undefined or infinite results are null with a status; nothing is clamped
(AGENTS.md:7, SPEC Math). |Gamma| > 1 is flagged PASSIVITY_VIOLATION, never
pulled back inside the unit circle (CAPABILITY_SURVEY U04, [20]).
"""

import cmath
import math

from .metrics import DOCUMENTED_REFERENCES, SWR_SPEC_MAX

TWO_PI = 2.0 * math.pi
DEFAULT_SWR_THRESHOLD = 2.0     # the SWR-under-2.0 listing in the vendor-hosted sketch [3]


def gamma_from_z(z, z0):
    return (z - z0) / (z + z0)


def z_from_gamma(g, z0):
    d = 1.0 - g
    if d == 0:
        return None
    return z0 * (1.0 + g) / d


def _equiv(value_x, f_hz):
    """Series-form L or C for a reactance at f (U13 formulae, CAPABILITY_SURVEY U13)."""
    if value_x is None:
        return {"kind": None, "henry": None, "farad": None}
    w = TWO_PI * f_hz
    if value_x > 0:
        return {"kind": "L", "henry": value_x / w, "farad": None}
    if value_x < 0:
        return {"kind": "C", "henry": None, "farad": -1.0 / (w * value_x)}
    return {"kind": "R", "henry": None, "farad": None}


def point(f_hz, z0, *, z=None, gamma=None):
    """One frequency point. Give either z (complex ohm) or gamma (complex)."""
    flags = []
    if (z is None) == (gamma is None):
        raise ValueError("give exactly one of z or gamma")
    if gamma is None:
        gamma = gamma_from_z(z, z0)
    else:
        z = z_from_gamma(gamma, z0)
    gm = abs(gamma)
    out = {"frequency_hz": f_hz, "reference_ohm": z0,
           "gamma_re": gamma.real, "gamma_im": gamma.imag, "gamma_mag": gm,
           "gamma_angle_deg": math.degrees(cmath.phase(gamma)) if gm else 0.0}
    if z0 not in DOCUMENTED_REFERENCES:
        flags.append("REFERENCE_NOT_DOCUMENTED")
    if gm == 0:
        out.update(swr=1.0, swr_status="OK", return_loss_db=None, return_loss_status="INFINITE")
    elif gm < 1:
        swr = (1 + gm) / (1 - gm)
        out.update(swr=swr, swr_status="OK", return_loss_db=-20 * math.log10(gm),
                   return_loss_status="OK")
        if swr > SWR_SPEC_MAX:
            flags.append("SWR_BEYOND_SPECIFIED_RANGE")
    elif gm == 1:
        out.update(swr=None, swr_status="INFINITE", return_loss_db=0.0, return_loss_status="OK")
        flags.append("SWR_BEYOND_SPECIFIED_RANGE")
    else:
        out.update(swr=None, swr_status="UNDEFINED", return_loss_db=-20 * math.log10(gm),
                   return_loss_status="UNDEFINED")
        flags.append("PASSIVITY_VIOLATION")
    if z is None:
        out.update(r_ohm=None, x_ohm=None, z_status="INFINITE", z_mag_ohm=None, phase_deg=None,
                   r_norm=None, x_norm=None,
                   parallel={"rp_ohm": None, "rp_status": "UNDEFINED",
                             "xp_ohm": None, "xp_status": "UNDEFINED"},
                   series_equivalent=_equiv(None, f_hz), parallel_equivalent=_equiv(None, f_hz))
    else:
        r, x = z.real, z.imag
        m2 = r * r + x * x
        par = {}
        if r == 0:
            par.update(rp_ohm=None, rp_status="INFINITE")
        else:
            par.update(rp_ohm=m2 / r, rp_status="OK")
        if x == 0:
            par.update(xp_ohm=None, xp_status="INFINITE")
        else:
            par.update(xp_ohm=m2 / x, xp_status="OK")
        out.update(r_ohm=r, x_ohm=x, z_status="OK", z_mag_ohm=math.hypot(r, x),
                   phase_deg=math.degrees(math.atan2(x, r)), r_norm=r / z0, x_norm=x / z0,
                   parallel=par, series_equivalent=_equiv(x, f_hz),
                   parallel_equivalent=_equiv(par["xp_ohm"], f_hz))
        if r < 0 and "PASSIVITY_VIOLATION" not in flags:
            flags.append("PASSIVITY_VIOLATION")
    out["flags"] = flags
    out["validity"] = ("INVALID" if "PASSIVITY_VIOLATION" in flags
                       else "FLAGGED" if [f for f in flags if f != "REFERENCE_NOT_DOCUMENTED"]
                       else "VALID")
    return out


def min_swr(points):
    """Sampled minimum; no interpolation. None when no point has a finite SWR."""
    best = None
    for p in points:
        if p["swr"] is not None and (best is None or p["swr"] < best["swr"]):
            best = p
    if best is None:
        return None
    return {"frequency_hz": best["frequency_hz"], "swr": best["swr"],
            "r_ohm": best["r_ohm"], "x_ohm": best["x_ohm"], "method": "sampled"}


def resonances(freqs, xs, rs=None):
    """X zero crossings between adjacent samples, by linear interpolation.

    A point whose X is exactly 0 is reported at that point. `None` in xs breaks
    the chain (no crossing is inferred across an undefined point)."""
    out = []
    n = len(freqs)
    for i in range(n):
        if xs[i] == 0:
            a = xs[i - 1] if i > 0 else None
            b = xs[i + 1] if i + 1 < n else None
            direction = "AT_SAMPLE"
            if a is not None and b is not None and a != 0 and b != 0 and (a < 0) != (b < 0):
                direction = "RISING" if b > a else "FALLING"
            out.append({"frequency_hz": float(freqs[i]), "direction": direction,
                        "between_hz": [freqs[i], freqs[i]], "x_bracket_ohm": [0.0, 0.0],
                        "r_ohm": rs[i] if rs else None, "method": "sample"})
    for i in range(n - 1):
        a, b = xs[i], xs[i + 1]
        if a is None or b is None or a == 0 or b == 0:
            continue
        if (a < 0) != (b < 0):
            f0, f1 = freqs[i], freqs[i + 1]
            t = a / (a - b)
            f = f0 + t * (f1 - f0)
            r = None
            if rs and rs[i] is not None and rs[i + 1] is not None:
                r = rs[i] + t * (rs[i + 1] - rs[i])
            out.append({"frequency_hz": f, "direction": "RISING" if b > a else "FALLING",
                        "between_hz": [f0, f1], "x_bracket_ohm": [a, b], "r_ohm": r,
                        "method": "linear"})
    out.sort(key=lambda c: c["frequency_hz"])
    return out


def swr_bandwidth(freqs, swrs, threshold):
    """Contiguous runs with SWR <= threshold. Edges interpolated linearly in SWR
    between the last sample inside and the first outside; a run that reaches the
    end of the sweep reports that edge as AT_SWEEP_EDGE (true edge not observed)."""
    if not (isinstance(threshold, (int, float)) and math.isfinite(threshold) and threshold >= 1):
        raise ValueError("threshold must be a finite SWR >= 1")
    n = len(freqs)
    inside = [s is not None and s <= threshold for s in swrs]
    runs = []
    i = 0
    while i < n:
        if not inside[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and inside[j + 1]:
            j += 1
        runs.append(_run(freqs, swrs, threshold, i, j))
        i = j + 1
    return {"threshold_swr": threshold, "runs": runs}


def _edge(freqs, swrs, thr, inner, outer):
    s_in, s_out = swrs[inner], swrs[outer]
    if s_out is None:
        return {"frequency_hz": float(freqs[inner]), "status": "NEXT_POINT_UNDEFINED"}
    t = (thr - s_in) / (s_out - s_in) if s_out != s_in else 0.0
    return {"frequency_hz": freqs[inner] + t * (freqs[outer] - freqs[inner]),
            "status": "INTERPOLATED"}


def _run(freqs, swrs, thr, i, j):
    lo = (_edge(freqs, swrs, thr, i, i - 1) if i > 0
          else {"frequency_hz": float(freqs[0]), "status": "AT_SWEEP_EDGE"})
    hi = (_edge(freqs, swrs, thr, j, j + 1) if j + 1 < len(freqs)
          else {"frequency_hz": float(freqs[-1]), "status": "AT_SWEEP_EDGE"})
    return {"sampled_low_hz": freqs[i], "sampled_high_hz": freqs[j],
            "sampled_width_hz": freqs[j] - freqs[i], "points": j - i + 1,
            "low": lo, "high": hi, "width_hz": hi["frequency_hz"] - lo["frequency_hz"],
            "width_is_lower_bound": "AT_SWEEP_EDGE" in (lo["status"], hi["status"])}


def analyze(freqs, z0, *, zs=None, gammas=None, swr_threshold=DEFAULT_SWR_THRESHOLD):
    """Per-point table plus minimum SWR, resonances and SWR bandwidth."""
    if (zs is None) == (gammas is None):
        raise ValueError("give exactly one of zs or gammas")
    if zs is not None:
        pts = [point(f, z0, z=z) for f, z in zip(freqs, zs)]
    else:
        pts = [point(f, z0, gamma=g) for f, g in zip(freqs, gammas)]
    xs = [p["x_ohm"] for p in pts]
    rs = [p["r_ohm"] for p in pts]
    return {
        "points": pts,
        "summary": {
            "min_swr": min_swr(pts),
            "resonances": resonances(freqs, xs, rs),
            "swr_bandwidth": swr_bandwidth(freqs, [p["swr"] for p in pts], swr_threshold),
            "step_hz": (freqs[1] - freqs[0]) if len(freqs) > 1 else None,
            "invalid_points": sum(1 for p in pts if p["validity"] == "INVALID"),
        },
    }
