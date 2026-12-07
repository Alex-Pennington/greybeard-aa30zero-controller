"""U10: time-domain reflectometry and distance to fault from a frequency sweep
(docs/ANALYSIS.md §6). Offline maths, pure Python, no numpy.

Method, after AntScope2's (CAPABILITY_SURVEY U10, [18] measurements.cpp:3258-3410):
reflection coefficient, a window, a zero-padded inverse transform, a running sum
for the step response, and an impedance profile. Two modes:

- bandpass (any uniform grid): h(t) = sum_k w_k G_k exp(j 2 pi f_k t) / sum_k w_k.
  |h| peaks at the round-trip delay of each reflection, scaled so that one
  reflection of magnitude |G| gives a peak of about |G|. It gives distance, not
  sign or impedance.
- lowpass (harmonic grid only, f_k = k * df, k = 1..N): DC is rebuilt from the
  two lowest points, the spectrum is made Hermitian and inverse transformed to a
  real impulse response; its running sum, started in the negative-time tail
  (the last 1/8 of the period), is the step response s(t), and
  Z(t) = Z0 (1 + s) / (1 - s). The DC rebuild is an estimate (flag
  DC_EXTRAPOLATED); the ohm figure is "a rough estimate" [19].

Distance d = VF c t / 2. Limits (CAPABILITY_SURVEY U10, inference from the
transform): resolution about VF c / (2 span), widened by the window; range
without aliasing VF c / (2 df). Low resolution on this instrument: at a 30 MHz
span and VF 0.66 it is about 3.3 m.
"""

import cmath
import math

from .sweepdata import AnalysisError

C0 = 299_792_458.0
WINDOWS = ("rect", "hann", "blackman")
# Null-to-null main-lobe width relative to rect: standard DFT window property
# (inference, not from a survey source).
MAINLOBE_FACTOR = {"rect": 1.0, "hann": 2.0, "blackman": 3.0}
MIN_POINTS = 8
NEG_FRACTION = 8            # lowpass: last 1/8 of the period is negative time
MAX_FFT = 4096
PEAKS = 5
RESOLUTION_LABEL = "low resolution: ~c*VF/(2*span)"


def fft(a, inverse=False):
    """Iterative radix-2 FFT. len(a) must be a power of two. Inverse is unscaled."""
    n = len(a)
    if n & (n - 1) or n == 0:
        raise ValueError("length must be a power of two")
    a = list(a)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j |= bit
        if i < j:
            a[i], a[j] = a[j], a[i]
    sign = 1 if inverse else -1
    length = 2
    while length <= n:
        wl = cmath.exp(sign * 2j * math.pi / length)
        half = length // 2
        for start in range(0, n, length):
            w = 1 + 0j
            for k in range(half):
                u = a[start + k]
                v = a[start + k + half] * w
                a[start + k] = u + v
                a[start + k + half] = u - v
                w *= wl
        length <<= 1
    return a


def window(name, n, half=False):
    """Symmetric window of n points, or (half=True) its falling half, w[0] = 1."""
    if name not in WINDOWS:
        raise AnalysisError("BAD_INPUT", f"window must be one of {WINDOWS}")
    if name == "rect":
        return [1.0] * n
    out = []
    for k in range(n):
        x = (0.5 + 0.5 * k / n) if half else ((k + 0.5) / n)   # position in (0, 1)
        p = 2 * math.pi * x
        if name == "hann":
            out.append(0.5 - 0.5 * math.cos(p))
        else:
            out.append(0.42 - 0.5 * math.cos(p) + 0.08 * math.cos(2 * p))
    if half:
        peak = out[0]
        out = [v / peak for v in out]
    return out


def _next_pow2(n):
    p = 1
    while p < n:
        p <<= 1
    return p


def grid_info(freqs):
    if len(freqs) < MIN_POINTS:
        raise AnalysisError("EMPTY_INPUT", f"TDR needs at least {MIN_POINTS} points")
    steps = [b - a for a, b in zip(freqs, freqs[1:])]
    df = (freqs[-1] - freqs[0]) / (len(freqs) - 1)
    dev = max(abs((freqs[0] + k * df) - f) for k, f in enumerate(freqs))
    if dev > 1.0:
        raise AnalysisError("NONUNIFORM_GRID",
                            f"TDR needs a uniform grid; deviation {dev:.1f} Hz "
                            f"(steps {min(steps)}-{max(steps)} Hz)")
    harmonic = abs(freqs[0] - df) <= 1.0
    return df, dev, harmonic


def _peaks(dist, mag, n):
    idx = [i for i in range(1, len(mag) - 1) if mag[i] >= mag[i - 1] and mag[i] > mag[i + 1]]
    idx.sort(key=lambda i: -mag[i])
    return [{"distance_m": dist[i], "magnitude": mag[i]} for i in sorted(idx[:n],
                                                                         key=lambda i: dist[i])]


def tdr(freqs, gammas, z0, *, vf=None, window_name="hann", mode="auto", include_trace=True):
    if mode not in ("auto", "bandpass", "lowpass"):
        raise AnalysisError("BAD_INPUT", "mode must be auto, bandpass or lowpass")
    if vf is not None and not (isinstance(vf, (int, float)) and math.isfinite(vf)
                               and 0 < vf <= 1):
        raise AnalysisError("BAD_RANGE", "vf must be in (0, 1]")
    df, dev, harmonic = grid_info(freqs)
    if mode == "lowpass" and not harmonic:
        raise AnalysisError("NOT_HARMONIC_GRID",
                            f"lowpass needs start == step (start {freqs[0]} Hz, step {df:g} Hz); "
                            "use bandpass or plan a harmonic sweep (analyze tdr-plan)")
    use_low = mode == "lowpass" or (mode == "auto" and harmonic)
    v = (vf if vf is not None else 1.0) * C0
    n = len(freqs)
    flags = []
    if dev > 0:
        flags.append("GRID_ROUNDED_WITHIN_1HZ")
    if vf is None:
        flags.append("VF_NOT_GIVEN_DISTANCES_ELECTRICAL")
    span = (freqs[-1] if use_low else freqs[-1] - freqs[0])
    out = {"mode": "lowpass" if use_low else "bandpass", "window": window_name,
           "velocity_factor": vf, "step_hz": df, "span_hz": span,
           "resolution_m": v / (2.0 * span),
           "resolution_window_factor": MAINLOBE_FACTOR.get(window_name),
           "resolution_label": RESOLUTION_LABEL,
           "range_m": v / (2.0 * df)}
    if use_low:
        m = min(_next_pow2(8 * (n + 1)), MAX_FFT)
        if m < 2 * (n + 1):
            m = _next_pow2(2 * (n + 1))
        w = window(window_name, n + 1, half=True)
        g1, g2 = gammas[0], gammas[1]
        mag0 = 2 * abs(g1) - abs(g2)
        ph1 = cmath.phase(g1)
        ph2 = ph1 + ((cmath.phase(g2) - ph1 + math.pi) % (2 * math.pi) - math.pi)
        ph0 = 2 * ph1 - ph2
        c = math.cos(ph0)
        dc = mag0 * (1.0 if c >= 0 else -1.0)
        flags.append("DC_EXTRAPOLATED")
        if abs(c) < 0.5:
            flags.append("DC_PHASE_AMBIGUOUS")
        spec = [0j] * m
        spec[0] = complex(dc * w[0], 0.0)
        for k in range(1, n + 1):
            val = gammas[k - 1] * w[k]
            spec[k] = val
            spec[m - k] = val.conjugate()
        h = [x.real / m for x in fft(spec, inverse=True)]
        # The windowed impulse of a reflection at t = 0 spreads to negative time,
        # which wraps to the end of the period. The last NEG_FRACTION of the
        # period is taken as negative time: the running sum starts there, and
        # those samples are not reported (range is reduced to match).
        neg = m // NEG_FRACTION
        keep = m - neg
        acc = sum(h[keep:])
        step = []
        for x in h[:keep]:
            acc += x
            step.append(acc)
        zprof = [None if s >= 1 else z0 * (1 + s) / (1 - s) for s in step]
        h = h[:keep]
        dt = 1.0 / (m * df)
        dist = [v * i * dt / 2.0 for i in range(keep)]
        out["range_m"] = out["range_m"] * keep / m
        out.update(dc_gamma=dc, fft_size=m,
                   peaks=_peaks(dist, [abs(x) for x in h], PEAKS))
        if include_trace:
            out["trace"] = {"distance_m": dist, "impulse": h, "step": step,
                            "impedance_ohm": zprof}
    else:
        m = min(_next_pow2(8 * n), MAX_FFT)
        if m < n:
            m = _next_pow2(n)
        w = window(window_name, n)
        a = [0j] * m
        for k in range(n):
            a[k] = gammas[k] * w[k]
        sw = sum(w)
        hm = [abs(x) / sw for x in fft(a, inverse=True)]
        dt = 1.0 / (m * df)
        dist = [v * i * dt / 2.0 for i in range(m)]
        out.update(fft_size=m, peaks=_peaks(dist, hm, PEAKS))
        if include_trace:
            out["trace"] = {"distance_m": dist, "magnitude": hm}
    out["flags"] = flags
    return out


def harmonic_plan(points_arg, max_hz=30_000_000, min_hz=60_000):
    """A sweep request whose records fall on f_k = k * df (lowpass TDR grid).
    Planning only; the sweep is still one operator click."""
    if isinstance(points_arg, bool) or not isinstance(points_arg, int) or points_arg < MIN_POINTS:
        raise AnalysisError("BAD_RANGE", f"points must be an integer >= {MIN_POINTS}")
    # records k = 0..N at start + k*step, with start = step: the top is (N+1)*step
    step = max_hz // (points_arg + 1)
    step -= step % 2                    # even step: even span, integer centre
    if step < min_hz:
        raise AnalysisError("BAD_RANGE", "too many points for a harmonic grid in range")
    span = step * points_arg
    center = step + span // 2
    return {"center_hz": center, "span_hz": span, "points_arg": points_arg, "step_hz": step,
            "start_hz": step, "end_hz": step + span,
            "kiosk_arguments": f"sweep --center-hz {center} --span-hz {span} "
                               f"--points {points_arg}",
            "notice": "Planning output only. Nothing was swept."}
