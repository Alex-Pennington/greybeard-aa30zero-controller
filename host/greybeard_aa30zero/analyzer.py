"""Synthetic AA-30.ZERO for MockTransport. Fixture only: it models the
documented commands (NATIVE_PROTOCOL.md:5-10) and the behaviour a profile
states, nothing more. Unknown commands get no reply, because the device's
reply to them is undocumented.
"""

import math
import re
from fractions import Fraction

from .profiles import COUNT_N, COUNT_N_PLUS_1

_FQ = re.compile(r"\Afq(\d+)\Z")
_SW = re.compile(r"\Asw(\d+)\Z")
_FRX = re.compile(r"\Afrx(\d+)\Z")


def fmt_mhz(hz):
    return f"{hz // 1_000_000}.{hz % 1_000_000:06d}"


def resistive(r_ohm):
    return lambda f_hz: (r_ohm, 0.0)


def series_rl(r_ohm, l_henry):
    return lambda f_hz: (r_ohm, 2 * math.pi * f_hz * l_henry)


def constant(r_ohm, x_ohm):
    return lambda f_hz: (r_ohm, x_ohm)


def table(points):
    """points: {frequency_hz: (raw R string, raw X string)}. Missing -> KeyError."""
    return lambda f_hz: points[f_hz]


# Synthetic replay of B03 (BENCH_RECORD.md:176-181): verbatim records, MHz, ohm,
# ohm. Bench evidence from a dummy load; no station data. The reference
# impedance and calibration were NOT DETERMINABLE (BENCH_RECORD.md:184).
B03_RECORDS = (
    "14.000000,58.825234,-1.480794",
    "14.500000,58.913628,-1.477532",
    "15.000000,58.842029,-1.621352",
)
B03_REQUEST = {"center_hz": 14_500_000, "span_hz": 1_000_000, "points_arg": 2}
B03_LOAD = table({14_000_000: ("58.825234", "-1.480794"),
                  14_500_000: ("58.913628", "-1.477532"),
                  15_000_000: ("58.842029", "-1.621352")})
# Observed: acks about 20 ms after each command; records from 81 ms to 244 ms
# after frx, in 4 chunks, OK with the last record (BENCH_RECORD.md:165-183).
# How the bytes split across the 4 chunks is NOT DETERMINABLE from the repo
# (the raw log is private). The replay delivers one record at 81 ms, one at
# 162 ms (synthetic) and the last record with OK at 244 ms.
B03_TIMING = {"ack_delay_s": 0.020, "record_times_s": (0.081, 0.162, 0.244)}


class SyntheticAnalyzer:
    def __init__(self, *, ver="AA-30 ZERO SIM", count_mode=COUNT_N_PLUS_1,
                 trailing_ok=False, load=None, ack_delay_s=0.02,
                 first_record_delay_s=0.08, record_interval_s=0.05,
                 record_times_s=None, reply_override=None, frx_hook=None,
                 open_noise=None, open_noise_delay_s=0.1, off_ok=False):
        self.ver = ver
        self.count_mode = count_mode
        self.trailing_ok = trailing_ok
        self.load = load or resistive(50.0)
        self.ack_delay_s = ack_delay_s
        self.first_record_delay_s = first_record_delay_s
        self.record_interval_s = record_interval_s
        self.record_times_s = record_times_s
        self.reply_override = reply_override or {}
        self.frx_hook = frx_hook
        self.open_noise = open_noise
        self.open_noise_delay_s = open_noise_delay_s
        # `off` -> OK only when asked: observed once on firmware 150
        # (BENCH_RECORD BR-2026-12-07-04). Otherwise no reply, as for any
        # command this fixture does not model.
        self.off_ok = off_ok
        self.off_count = 0
        self.center_hz = None
        self.span_hz = None
        self.frx_count = 0
        self.commands = []
        self._rx = bytearray()

    def on_open(self, now):
        if self.open_noise:
            return [(now + self.open_noise_delay_s, self.open_noise)]
        return []

    def receive(self, data, now):
        self._rx.extend(data)
        out = []
        while b"\r\n" in self._rx:
            i = self._rx.index(b"\r\n")
            cmd = self._rx[:i].decode("ascii", "replace")
            del self._rx[:i + 2]
            out.extend(self._handle(cmd, now))
        return out

    def _ack(self, now, text):
        return [(now + self.ack_delay_s, text.encode("ascii") + b"\r\n")]

    def _handle(self, cmd, now):
        self.commands.append(cmd)
        low = cmd.lower()
        for prefix, reply in self.reply_override.items():
            if low.startswith(prefix):
                return reply(cmd, now) if callable(reply) else [(now + d, b) for d, b in reply]
        if low == "ver":
            return self._ack(now, self.ver)
        m = _FQ.match(low)
        if m:
            self.center_hz = int(m.group(1))
            return self._ack(now, "OK")
        m = _SW.match(low)
        if m:
            self.span_hz = int(m.group(1))
            return self._ack(now, "OK")
        m = _FRX.match(low)
        if m:
            self.frx_count += 1
            return self._sweep(int(m.group(1)), now)
        if low == "off":
            self.off_count += 1
            return self._ack(now, "OK") if self.off_ok else []
        return []

    def sweep_lines(self, n):
        if self.center_hz is None or self.span_hz is None:
            return []
        start = Fraction(self.center_hz) - Fraction(self.span_hz, 2)
        if self.count_mode == COUNT_N_PLUS_1:
            count, div = n + 1, n
        elif self.count_mode == COUNT_N:
            count, div = n, n - 1
        else:
            return []
        lines = []
        for i in range(count):
            f = start + (Fraction(self.span_hz * i, div) if div else Fraction(self.span_hz, 2))
            hz = round(f)
            r, x = self.load(hz)
            r_txt = r if isinstance(r, str) else f"{r:.6f}"
            x_txt = x if isinstance(x, str) else f"{x:.6f}"
            lines.append(f"{fmt_mhz(hz)},{r_txt},{x_txt}")
        return lines

    def _sweep(self, n, now):
        lines = self.sweep_lines(n)
        if self.trailing_ok:
            lines = lines + ["OK"]
        if self.frx_hook is not None:
            lines = self.frx_hook(lines)
        out = []
        recs = list(lines)
        if self.record_times_s is not None and len(self.record_times_s) >= 1:
            # Replay timing: spread lines over the given chunk times; the last
            # chunk carries every remaining line (the OK rides with the last record).
            times = list(self.record_times_s)
            for i, ln in enumerate(recs):
                t = times[min(i, len(times) - 1)]
                out.append((now + t, ln.encode("ascii") + b"\r\n"))
            return out
        for i, ln in enumerate(recs):
            t = self.first_record_delay_s + i * self.record_interval_s
            if ln == "OK" and self.trailing_ok and i == len(recs) - 1 and i > 0:
                t = self.first_record_delay_s + (i - 1) * self.record_interval_s
            out.append((now + t, ln.encode("ascii") + b"\r\n"))
        return out


def b03_replay_analyzer(**overrides):
    kw = dict(ver="AA-30 ZERO 150", count_mode=COUNT_N_PLUS_1, trailing_ok=True,
              load=B03_LOAD, ack_delay_s=B03_TIMING["ack_delay_s"],
              record_times_s=B03_TIMING["record_times_s"])
    kw.update(overrides)
    return SyntheticAnalyzer(**kw)


LOADS = {
    "50": resistive(50.0),
    "100": resistive(100.0),
    "25": resistive(25.0),
    "reactive": constant(50.0, 50.0),
    "b03-replay": B03_LOAD,
}
