"""Synthetic sweep fixtures for analysis tests and docs (AGENTS.md:4, :7).

Pure maths: no port, no device, no RF. Each output carries
schema `greybeard-aa30zero/synthetic-sweep/1`, `simulated: true`,
`synthetic: true` and the model it came from, so it can never pass for a
measurement. Records are formatted like firmware 150's (MHz with 6 decimals,
ohm with 6 decimals; BENCH_RECORD BR-2026-12-07-03) and must pass the strict
record parser, so a model that leaves the published R/X range is refused, not
clamped.

Models:
  rlc     series R, L, C:  Z = R + j(wL - 1/(wC))
  line    lossy line of Z0, length, velocity factor and loss (dB/m, frequency
          independent) ending open, short or in a resistor:
          Zin = Z0 (ZL + Z0 tanh(gl)) / (Z0 + ZL tanh(gl)),  g = a + jb,
          a = loss_db_per_m / (20 log10 e), b = 2 pi f / (VF c)
  sol-*   the open, short, 50-ohm load or a series-RLC DUT seen through the
          injected error terms ERROR_TERMS (calibration.forward)
"""

import cmath
import math

from . import calibration
from .profiles import BENCH_FW150
from .records import RecordError, parse_record
from .request import RequestError, validate_request
from .sweepdata import SYNTH_SCHEMA, AnalysisError

C0 = 299_792_458.0
NP_PER_DB = 1.0 / (20.0 * math.log10(math.e))
SYNTH_PROFILE = "synthetic"
SOL_DUT = {"r_ohm": 30.0, "l_henry": 0.25e-6, "c_farad": 400e-12}


def fmt_mhz(hz):
    return f"{hz // 1_000_000}.{hz % 1_000_000:06d}"


def error_terms(f_hz):
    """Injected, smooth error terms: a small directivity, a source match and a
    lead delay. Values are a fixture, not a property of any analyzer."""
    w = 2 * math.pi * f_hz
    e00 = 0.01 + 0.03 * cmath.exp(-1j * w * 0.5e-9)
    e11 = 0.08 * cmath.exp(-1j * w * 1.0e-9)
    e01e10 = 0.85 * cmath.exp(-1j * w * 2.0e-9)
    return e00, e11, e01e10


ERROR_TERMS = "e00 = 0.01 + 0.03 exp(-jw 0.5ns); e11 = 0.08 exp(-jw 1ns); " \
              "e01e10 = 0.85 exp(-jw 2ns)"


def rlc_z(f_hz, r_ohm, l_henry, c_farad):
    w = 2 * math.pi * f_hz
    x = 0.0
    if l_henry:
        x += w * l_henry
    if c_farad:
        x -= 1.0 / (w * c_farad)
    return complex(r_ohm, x)


def line_z(f_hz, *, z0_line, length_m, vf, loss_db_per_m, termination):
    g = complex(loss_db_per_m * NP_PER_DB, 2 * math.pi * f_hz / (vf * C0)) * length_m
    th = cmath.tanh(g)
    if termination == "open":
        return z0_line / th
    if termination == "short":
        return z0_line * th
    zl = complex(float(termination), 0.0)
    return z0_line * (zl + z0_line * th) / (z0_line + zl * th)


def grid(center_hz, span_hz, points_arg):
    """N+1 frequencies like the bench profile; exact integer Hz only."""
    try:
        validate_request(center_hz, span_hz, points_arg, 50.0, BENCH_FW150)
    except RequestError as e:
        raise AnalysisError(e.reason, e.detail)
    if span_hz % points_arg:
        raise AnalysisError("BAD_RANGE", "span must divide evenly by points for an integer-Hz grid")
    start, step = center_hz - span_hz // 2, span_hz // points_arg
    return [start + k * step for k in range(points_arg + 1)]


def model_fn(kind, params):
    if kind == "rlc":
        return lambda f: rlc_z(f, params["r_ohm"], params["l_henry"], params["c_farad"])
    if kind == "line":
        return lambda f: line_z(f, z0_line=params["z0_line"], length_m=params["length_m"],
                                vf=params["vf"], loss_db_per_m=params["loss_db_per_m"],
                                termination=params["termination"])
    if kind in ("sol-open", "sol-short", "sol-load", "sol-dut"):
        raw_ref = 50.0

        def f_sol(f):
            if kind == "sol-dut":
                ga = calibration.gamma_from_z(rlc_z(f, **SOL_DUT), raw_ref)
            else:
                ga = {"sol-open": 1 + 0j, "sol-short": -1 + 0j, "sol-load": 0j}[kind]
            gm = calibration.forward(ga, *error_terms(f))
            return raw_ref * (1 + gm) / (1 - gm)
        return f_sol
    raise AnalysisError("BAD_INPUT", f"unknown synthetic kind {kind!r}")


def synth_sweep(kind, center_hz, span_hz, points_arg, **params):
    """A synthetic-sweep document (dict)."""
    freqs = grid(center_hz, span_hz, points_arg)
    fn = model_fn(kind, params)
    rows = []
    for f in freqs:
        z = fn(f)
        line = f"{fmt_mhz(f)},{z.real:.6f},{z.imag:.6f}"
        try:
            rec = parse_record(line)
        except RecordError as e:
            raise AnalysisError("SYNTH_OUT_OF_RANGE",
                                f"model gives a record the parser refuses at {f} Hz: {e.detail}")
        rows.append({"record": rec.as_dict()})
    model = {"kind": kind, "params": params}
    if kind.startswith("sol-"):
        model["error_terms"] = ERROR_TERMS
        if kind == "sol-dut":
            model["dut"] = dict(SOL_DUT)
    return {
        "schema": SYNTH_SCHEMA,
        "status": "COMPLETE",
        "simulated": True,
        "synthetic": True,
        "notice": "SYNTHETIC: computed from a model. No device, no port, no RF.",
        "model": model,
        "request": {"center_hz": center_hz, "span_hz": span_hz, "points_arg": points_arg,
                    "reference_ohm": 50.0, "start_hz": freqs[0], "end_hz": freqs[-1]},
        "profile": {"profile_id": SYNTH_PROFILE},
        "validity": {"simulated": True, "completion": "COMPLETE", "quarantined": False,
                     "calibration": "UNCALIBRATED", "reference_ohm": 50.0},
        "records": rows,
    }
