"""Impedance metrics against an explicit positive reference (SPEC Math, AA-15).

Z = R + jX; |Z| = hypot(R, X); phase = atan2(X, R);
Gamma = (Z - Z0) / (Z + Z0); SWR = (1 + |G|) / (1 - |G|) for |G| < 1;
return loss = -20 log10 |G|.

Non-finite results are never emitted as numbers. A perfect match has an
INFINITE return loss (value null); |G| = 1 has an INFINITE SWR (value null);
|G| > 1 (passivity violation) has an UNDEFINED SWR and is flagged. Nothing is
clamped. SWR above the published 1-100 range is labelled, not altered.
"""

import math

from .request import RequestError, validate_reference

DOCUMENTED_REFERENCES = (25.0, 50.0, 75.0, 100.0)   # HARDWARE.md:8
SWR_SPEC_MAX = 100.0                                 # HARDWARE.md:9


def compute(r, x, z0):
    """r, x: numbers (Decimal accepted). z0: positive finite reference."""
    try:
        z0 = validate_reference(z0)
    except RequestError as e:
        return _invalid(z0, f"invalid reference: {e.detail}")
    try:
        r = float(r)
        x = float(x)
    except (TypeError, ValueError):
        return _invalid(z0, "impedance is not numeric")
    if not (math.isfinite(r) and math.isfinite(x)):
        return _invalid(z0, "impedance is not finite")
    flags = []
    if z0 not in DOCUMENTED_REFERENCES:
        flags.append("REFERENCE_NOT_DOCUMENTED")
    if r < 0:
        flags.append("PASSIVITY_VIOLATION")
    num = math.hypot(r - z0, x)
    den = math.hypot(r + z0, x)
    out = {
        "reference_ohm": z0,
        "z_mag_ohm": math.hypot(r, x),
        "phase_deg": math.degrees(math.atan2(x, r)),
    }
    if den == 0:
        out.update(gamma_re=None, gamma_im=None, gamma_mag=None, swr=None,
                   swr_status="UNDEFINED", return_loss_db=None,
                   return_loss_status="UNDEFINED")
        flags.append("GAMMA_UNDEFINED")
        return _close(out, flags, invalid=True)
    g = complex(r - z0, x) / complex(r + z0, x)
    gm = num / den
    out.update(gamma_re=g.real, gamma_im=g.imag, gamma_mag=gm)
    if gm == 0:
        out.update(swr=1.0, swr_status="OK", return_loss_db=None, return_loss_status="INFINITE")
    elif gm < 1:
        swr = (1 + gm) / (1 - gm)
        out.update(swr=swr, swr_status="OK",
                   return_loss_db=-20 * math.log10(gm), return_loss_status="OK")
        if swr > SWR_SPEC_MAX:
            flags.append("SWR_BEYOND_SPECIFIED_RANGE")
    elif gm == 1:
        out.update(swr=None, swr_status="INFINITE", return_loss_db=0.0, return_loss_status="OK")
        flags.append("SWR_BEYOND_SPECIFIED_RANGE")
    else:
        out.update(swr=None, swr_status="UNDEFINED",
                   return_loss_db=-20 * math.log10(gm), return_loss_status="UNDEFINED")
        if "PASSIVITY_VIOLATION" not in flags:
            flags.append("PASSIVITY_VIOLATION")
    return _close(out, flags, invalid="PASSIVITY_VIOLATION" in flags)


def _close(out, flags, invalid=False):
    out["flags"] = flags
    if invalid:
        out["validity"] = "INVALID"
    elif [f for f in flags if f != "REFERENCE_NOT_DOCUMENTED"]:
        out["validity"] = "FLAGGED"
    else:
        out["validity"] = "VALID"
    out["reason"] = ";".join(flags) if flags else "OK"
    return out


def _invalid(z0, why):
    ref = z0 if isinstance(z0, (int, float)) and not isinstance(z0, bool) and math.isfinite(z0) else None
    return {"reference_ohm": ref, "z_mag_ohm": None, "phase_deg": None,
            "gamma_re": None, "gamma_im": None, "gamma_mag": None,
            "swr": None, "swr_status": "UNDEFINED",
            "return_loss_db": None, "return_loss_status": "UNDEFINED",
            "flags": ["INVALID_INPUT"], "validity": "INVALID", "reason": why}
