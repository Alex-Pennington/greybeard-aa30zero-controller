"""Clocks. FakeClock is deterministic and only moves when told to."""

import time


class FakeClock:
    """Monotonic fake clock with integer-nanosecond resolution, so repeated
    small waits do not accumulate float error."""

    def __init__(self, start_s=0.0):
        self._ns = int(round(start_s * 1e9))

    def now(self):
        return self._ns / 1e9

    def wait(self, seconds):
        if seconds < 0:
            raise ValueError("negative wait")
        self._ns += int(round(seconds * 1e9))

    advance = wait


class MonotonicClock:
    """Real monotonic clock, for the serial adapter only."""

    def now(self):
        return time.monotonic()

    def wait(self, seconds):
        time.sleep(seconds)
