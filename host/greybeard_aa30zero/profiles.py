"""Firmware profiles. A profile states count and completion semantics
explicitly; nothing is auto-detected (NATIVE_PROTOCOL.md:12, SPEC AA-11).

Timing limits are tool limits, not device facts (NATIVE_PROTOCOL.md:14,
RF_PLAN.md:145). The bench profile's values follow bench_b03_sweep.py:139-143.
"""

from dataclasses import dataclass, asdict
from fractions import Fraction

COUNT_N = "N"
COUNT_N_PLUS_1 = "N+1"
COMPLETION_COUNT = "COUNT"                  # complete at count, then a quiet window
COMPLETION_COUNT_THEN_OK = "COUNT_THEN_OK"  # complete only on OK after the last record


@dataclass(frozen=True)
class Profile:
    profile_id: str
    description: str
    count_mode: object          # COUNT_N, COUNT_N_PLUS_1 or None (unknown)
    completion: object          # COMPLETION_* or None (unknown)
    expected_ver: object        # exact `ver` reply, or None (unknown)
    baud: object                # host baud, or None
    evidence: str
    hardware_verified: bool = False
    max_line: int = 256
    max_points: int = 1001
    silent_window_s: float = 3.0
    ack_deadline_s: float = 2.0
    inter_record_s: float = 5.0
    transaction_s: float = 20.0
    post_completion_quiet_s: float = 3.0
    freq_tolerance_hz: int = 1
    poll_s: float = 0.01

    def known(self):
        return (self.count_mode in (COUNT_N, COUNT_N_PLUS_1)
                and self.completion in (COMPLETION_COUNT, COMPLETION_COUNT_THEN_OK)
                and isinstance(self.expected_ver, str))

    def expected_count(self, points_arg):
        if self.count_mode == COUNT_N_PLUS_1:
            return points_arg + 1
        if self.count_mode == COUNT_N:
            return points_arg
        raise ValueError("unknown profile has no expected count")

    def min_points_arg(self):
        return 2 if self.count_mode == COUNT_N else 1

    def expected_frequencies(self, start_hz, span_hz, points_arg):
        """Exact (Fraction) expected point frequencies, endpoints inclusive."""
        n = self.expected_count(points_arg)
        if n == 1:
            return [Fraction(start_hz) + Fraction(span_hz, 2)]
        return [Fraction(start_hz) + Fraction(span_hz * i, n - 1) for i in range(n)]

    def summary(self):
        d = asdict(self)
        d["known"] = self.known()
        return d


SIM_N = Profile(
    profile_id="sim-n",
    description="Synthetic fixture: frx<N> returns N inclusive points, no trailing line.",
    count_mode=COUNT_N, completion=COMPLETION_COUNT,
    expected_ver="AA-30 ZERO SIM", baud=None,
    evidence="Fixture only. N semantics per WB9RAA note (DECISIONS.md:69); not observed.",
    silent_window_s=0.5, post_completion_quiet_s=0.5,
)

SIM_N_PLUS_1 = Profile(
    profile_id="sim-n-plus-1",
    description="Synthetic fixture: frx<N> returns N+1 inclusive points, no trailing line.",
    count_mode=COUNT_N_PLUS_1, completion=COMPLETION_COUNT,
    expected_ver="AA-30 ZERO SIM", baud=None,
    evidence="Fixture only. N+1 per manufacturer FRX10 example (NATIVE_PROTOCOL.md:12).",
    silent_window_s=0.5, post_completion_quiet_s=0.5,
)

BENCH_FW150 = Profile(
    profile_id="aa30zero-fw150-bench",
    description=("Observed bench device: N+1 inclusive points followed by OK; "
                 "firmware 'AA-30 ZERO 150'; host 38400 8N1."),
    count_mode=COUNT_N_PLUS_1, completion=COMPLETION_COUNT_THEN_OK,
    expected_ver="AA-30 ZERO 150", baud=38400,
    evidence=("One observation each: ver reply BENCH_RECORD BR-2026-12-07-02; "
              "frx2 -> 3 records then OK BR-2026-12-07-03; DECISIONS D02-D04. "
              "RF-off after OK NOT DETERMINABLE (D05)."),
    hardware_verified=False,
)

UNKNOWN = Profile(
    profile_id="unknown",
    description="No tested profile. Denies measurement.",
    count_mode=None, completion=None, expected_ver=None, baud=None,
    evidence="none",
)

PROFILES = {p.profile_id: p for p in (SIM_N, SIM_N_PLUS_1, BENCH_FW150, UNKNOWN)}


def get_profile(profile_id):
    return PROFILES.get(profile_id, UNKNOWN)
