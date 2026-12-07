"""Independent safety observations, mock only (SPEC AA-07, AA-08).

An observation is route, inhibit and external-RF state with the time it was
observed. Only ISOLATED / ASSERTED / ABSENT, fresh and valid, is safe. Unknown
is not false: anything else denies measurement. These come from a mock source
separate from the analyzer transport, never from command echoes.
"""

from dataclasses import dataclass, replace

SAFE_ROUTE, SAFE_INHIBIT, SAFE_RF = "ISOLATED", "ASSERTED", "ABSENT"


@dataclass(frozen=True)
class Observation:
    route: str = "UNKNOWN"
    inhibit: str = "UNKNOWN"
    external_rf: str = "UNKNOWN"
    observed_at: object = None
    valid: bool = True

    def as_dict(self, now=None):
        d = {"route": self.route, "inhibit": self.inhibit, "external_rf": self.external_rf,
             "observed_at": self.observed_at, "valid": self.valid}
        d["age_s"] = None if (now is None or self.observed_at is None) else now - self.observed_at
        return d


def evaluate(obs, now, max_age_s):
    """Return (ok, reason)."""
    if obs is None or not obs.valid or obs.observed_at is None:
        return False, "INTERLOCK_OPEN"
    if now - obs.observed_at > max_age_s or now < obs.observed_at:
        return False, "INTERLOCK_OPEN"
    if obs.inhibit != SAFE_INHIBIT:
        return False, "INTERLOCK_OPEN"
    if obs.route != SAFE_ROUTE:
        return False, "ROUTE_UNKNOWN"
    if obs.external_rf != SAFE_RF:
        return False, "RF_UNKNOWN"
    return True, "OK"


class MockSafety:
    """Scriptable source. With `live=True` the current observation is
    re-stamped at every read (a sensor that keeps reporting); with
    `live=False` it keeps its stamp and goes stale."""

    def __init__(self, obs=None, live=True):
        self._obs = obs or Observation()
        self._live = live
        self._schedule = []   # (t, Observation, live)

    def set(self, live=None, **fields):
        self._obs = replace(self._obs, **fields)
        if live is not None:
            self._live = live

    def schedule(self, t, live=None, **fields):
        self._schedule.append((t, fields, live))
        self._schedule.sort(key=lambda e: e[0])

    def observe(self, now):
        while self._schedule and self._schedule[0][0] <= now:
            t, fields, live = self._schedule.pop(0)
            if "observed_at" not in fields:
                fields = dict(fields, observed_at=t)
            self.set(live=live, **fields)
        if self._live:
            return replace(self._obs, observed_at=now)
        return self._obs


def safe_bench(live=True):
    """Simulated safe bench observations (labelled simulated wherever used)."""
    return MockSafety(Observation(SAFE_ROUTE, SAFE_INHIBIT, SAFE_RF, 0.0, True), live=live)
