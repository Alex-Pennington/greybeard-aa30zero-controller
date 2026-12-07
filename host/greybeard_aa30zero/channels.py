"""U02 support: per-channel sweep planning and evaluation (docs/ANALYSIS.md §3).

Planning only. `plan` prints one narrow sweep request per channel; it starts
nothing. Each request is still one separate operator click (DECISIONS
"Rulings A and B": one sweep per click, no schedule, no loop, no retry). A batch
runner is not built: whether one operator action may run the whole list is an
open question for Alex (CAPABILITY_SURVEY U02 "Fit").

The printed arguments carry no approval flag: Ruling A's standing approval
covers the bench dummy load only, and a channel check is antenna use.

Grid arithmetic (CAPABILITY_SURVEY §3.3, from BR-2026-12-07-03): records fall at
centre - span/2 + k*span/N for k = 0..N, so an even N puts record N/2 exactly on
the centre. The span must also divide by N, so every record lands on an integer
Hz (the parser refuses finer than 1 Hz, records.py). The smallest span firmware
150 accepts is NOT DETERMINABLE (CAPABILITY_SURVEY ND-04), so the span is the
caller's choice; the only form run on this unit is sw1000000 with frx2.

The channel list is private station data and stays out of Git (AGENTS.md:8).
"""

import math

from .impedance import gamma_from_z, point
from .profiles import BENCH_FW150
from .request import RequestError, validate_request
from .sweepdata import AnalysisError

MAX_CHANNELS = 1000


def parse_channel_text(text):
    """One integer Hz per line; blank lines and '#' comments ignored."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        s = line.split("#", 1)[0].strip()
        if not s:
            continue
        if not s.isdigit():
            raise AnalysisError("BAD_INPUT", f"channel line {n}: {s!r} is not an integer Hz")
        out.append(int(s))
    return check_channels(out)


def check_channels(chans):
    if not chans:
        raise AnalysisError("EMPTY_INPUT", "no channel frequencies")
    if len(chans) > MAX_CHANNELS:
        raise AnalysisError("BAD_INPUT", f"{len(chans)} channels exceeds the bound {MAX_CHANNELS}")
    for c in chans:
        if isinstance(c, bool) or not isinstance(c, int) or c <= 0:
            raise AnalysisError("BAD_INPUT", f"channel {c!r} is not a positive integer Hz")
    if len(set(chans)) != len(chans):
        raise AnalysisError("BAD_INPUT", "duplicate channel frequency")
    return sorted(chans)


def plan(channels, span_hz, points_arg=2, reference_ohm=50.0):
    chans = check_channels(list(channels))
    if isinstance(points_arg, bool) or not isinstance(points_arg, int) or points_arg < 2 \
            or points_arg % 2:
        raise AnalysisError("BAD_RANGE", "points must be an even integer >= 2, so a record lands "
                                         "on the channel (CAPABILITY_SURVEY §3.3)")
    if isinstance(span_hz, bool) or not isinstance(span_hz, int) or span_hz <= 0:
        raise AnalysisError("BAD_RANGE", "span_hz must be a positive integer")
    if span_hz % points_arg:
        raise AnalysisError("BAD_RANGE", f"span {span_hz} must divide by points ({points_arg}) "
                                         "for integer-Hz records")
    step = span_hz // points_arg
    requests, refused = [], []
    for ch in chans:
        try:
            req = validate_request(ch, span_hz, points_arg, reference_ohm, BENCH_FW150)
        except RequestError as e:
            refused.append({"channel_hz": ch, "reason": e.reason, "detail": e.detail})
            continue
        freqs = [req.start_hz + k * step for k in range(points_arg + 1)]
        assert freqs[points_arg // 2] == ch
        requests.append({
            "channel_hz": ch, "center_hz": ch, "span_hz": span_hz, "points_arg": points_arg,
            "expected_frequencies_hz": freqs, "channel_record_index": points_arg // 2,
            "kiosk_arguments": (f"sweep --center-hz {ch} --span-hz {span_hz} "
                                f"--points {points_arg} --reference-ohm {reference_ohm:g}"),
        })
    return {
        "requests": requests, "refused": refused,
        "notice": ("Planning output only. Nothing was swept. Each request is one separate "
                   "operator click; there is no batch runner. A failed channel is reported "
                   "failed, not re-swept."),
        "approval": ("No approval flag is printed. Ruling A covers the bench dummy load only "
                     "(\"Antenna use stays out\", DECISIONS \"Rulings A and B\"); a channel "
                     "sweep on an antenna needs its own approval."),
        "span_evidence": ("Smallest span accepted by firmware 150: NOT DETERMINABLE "
                          "(CAPABILITY_SURVEY ND-04). Bench-run form: sw1000000, frx2 "
                          "(BR-2026-12-07-03)."),
    }


def evaluate(channels, measured, z0, swr_limit=None):
    """measured: list of (provenance_summary, freqs, gammas). Exact-Hz lookup only."""
    chans = check_channels(list(channels))
    if swr_limit is not None and not (isinstance(swr_limit, (int, float))
                                      and math.isfinite(swr_limit) and swr_limit >= 1):
        raise AnalysisError("BAD_RANGE", "swr_limit must be a finite SWR >= 1")
    out = []
    for ch in chans:
        hits = []
        for prov, freqs, gammas in measured:
            if ch in freqs:
                i = freqs.index(ch)
                p = point(ch, z0, gamma=gammas[i])
                swrs = [point(f, z0, gamma=g)["swr"] for f, g in zip(freqs, gammas)]
                finite = [s for s in swrs if s is not None]
                verdict = None
                if swr_limit is not None:
                    verdict = "PASS" if (p["swr"] is not None and p["swr"] <= swr_limit) \
                        else "FAIL"
                hits.append({"source": prov.get("source"), "sha256": prov.get("sha256"),
                             "swr": p["swr"], "swr_status": p["swr_status"],
                             "return_loss_db": p["return_loss_db"], "r_ohm": p["r_ohm"],
                             "x_ohm": p["x_ohm"], "validity": p["validity"],
                             "sweep_swr_min": min(finite) if finite else None,
                             "sweep_swr_max": max(finite) if finite else None,
                             "verdict": verdict})
        if not hits:
            status = "NOT_MEASURED"
        elif swr_limit is None:
            status = "MEASURED"
        else:
            status = "FAIL" if any(h["verdict"] == "FAIL" for h in hits) else "PASS"
        out.append({"channel_hz": ch, "status": status, "measurements": hits,
                    "multiple": len(hits) > 1})
    counts = {}
    for c in out:
        counts[c["status"]] = counts.get(c["status"], 0) + 1
    return {"swr_limit": swr_limit, "channels": out, "counts": counts}


def gammas_for(sweep, z0):
    return [gamma_from_z(z, z0) for z in sweep.z]
