"""Sweep request validation (SPEC AA-05, AA-06; T03).

Center and span are integer Hz. Endpoints are center -/+ span/2 and must lie in
60,000-30,000,000 Hz inclusive. An odd span gives half-Hz endpoints, which are
rejected; zero span is undocumented (NATIVE_PROTOCOL.md:12) and rejected.
"""

import math
from dataclasses import dataclass

from .records import MIN_HZ, MAX_HZ


class RequestError(Exception):
    def __init__(self, reason, detail):
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


def _strict_int(value, name):
    if isinstance(value, bool) or not isinstance(value, int):
        raise RequestError("BAD_RANGE", f"{name} must be an integer")
    return value


def validate_reference(z0):
    if isinstance(z0, bool) or not isinstance(z0, (int, float)):
        raise RequestError("BAD_RANGE", "reference_ohm must be a number")
    z0 = float(z0)
    if not math.isfinite(z0) or z0 <= 0:
        raise RequestError("BAD_RANGE", "reference_ohm must be finite and positive")
    return z0


@dataclass(frozen=True)
class SweepRequest:
    center_hz: int
    span_hz: int
    points_arg: int
    reference_ohm: float

    @property
    def start_hz(self):
        return self.center_hz - self.span_hz // 2

    @property
    def end_hz(self):
        return self.center_hz + self.span_hz // 2

    def commands(self):
        return (f"fq{self.center_hz}\r\n".encode("ascii"),
                f"sw{self.span_hz}\r\n".encode("ascii"),
                f"frx{self.points_arg}\r\n".encode("ascii"))

    def as_dict(self):
        return {"center_hz": self.center_hz, "span_hz": self.span_hz,
                "points_arg": self.points_arg, "reference_ohm": self.reference_ohm,
                "start_hz": self.start_hz, "end_hz": self.end_hz}


def validate_request(center_hz, span_hz, points_arg, reference_ohm, profile):
    center = _strict_int(center_hz, "center_hz")
    span = _strict_int(span_hz, "span_hz")
    points = _strict_int(points_arg, "points_arg")
    z0 = validate_reference(reference_ohm)
    if not MIN_HZ <= center <= MAX_HZ:
        raise RequestError("BAD_RANGE", f"center {center} Hz outside {MIN_HZ}-{MAX_HZ}")
    if span <= 0:
        raise RequestError("BAD_RANGE", "span must be positive")
    if span % 2:
        raise RequestError("BAD_RANGE", "odd span gives half-Hz endpoints")
    start, end = center - span // 2, center + span // 2
    if start < MIN_HZ or end > MAX_HZ:
        raise RequestError("BAD_RANGE", f"endpoints {start}-{end} Hz outside {MIN_HZ}-{MAX_HZ}")
    if not profile.known():
        raise RequestError("UNKNOWN_PROFILE", f"profile {profile.profile_id} is not a tested profile")
    if points < profile.min_points_arg():
        raise RequestError("BAD_RANGE", f"points_arg must be >= {profile.min_points_arg()}")
    if profile.expected_count(points) > profile.max_points:
        raise RequestError("BAD_RANGE", f"{profile.expected_count(points)} points exceeds bound {profile.max_points}")
    return SweepRequest(center, span, points, z0)
