"""One native transaction, stepped by the caller.

Steps are drawn from SILENT, VER, FQ, SW, FRX, in that order. SILENT reads for
the profile's silent window and fails on any byte (bench_b03_sweep.py:287-290).
VER/FQ/SW write once and require exactly one expected reply line within the
ack deadline, with nothing after it. FRX writes once; after that no byte is
ever written (`_write` refuses). Records go through the strict parser and the
RecordAssembler. There is no retry anywhere: any failure ends the transaction.

A transaction that does not start with SILENT first does one read before its
first write; any byte there is unsolicited (old-session data) and fails with
REPLAY, so old records are never attributed to a new sweep (AA-12).
"""

from dataclasses import dataclass, field

from .decoder import DecodeError, LineDecoder
from .profiles import COMPLETION_COUNT, COMPLETION_COUNT_THEN_OK
from .records import RecordError, parse_record
from .transport import TransportError

SILENT, VER, FQ, SW, FRX = "SILENT", "VER", "FQ", "SW", "FRX"
_ORDER = (SILENT, VER, FQ, SW, FRX)

IDENTIFY_STEPS = (SILENT, VER)
MEASURE_STEPS = (FQ, SW, FRX)
FULL_STEPS = (SILENT, VER, FQ, SW, FRX)

# Result status values
COMPLETE = "COMPLETE"        # validated record set
OK = "OK"                    # non-sweep transaction succeeded
NOT_RUN = "NOT_RUN"          # failed before frx: no RF command sent
PARTIAL = "PARTIAL"          # frx sent; timeout/cancel/link loss; quarantined
INVALID = "INVALID"          # frx sent; bad/extra/mismatched data; quarantined

RF_NOTICE = ("RF state UNKNOWN after frx: no stop command is documented and "
             "completion, timeout or port close does not prove RF off. "
             "Remove the analyzer's power (unplug the Uno USB) to stop RF.")


class RecordAssembler:
    def __init__(self, request, profile):
        self.profile = profile
        self.expected = profile.expected_frequencies(request.start_hz, request.span_hz,
                                                     request.points_arg)
        self.records = []
        self.ok_seen = False

    @property
    def complete(self):
        if len(self.records) != len(self.expected):
            return False
        if self.profile.completion == COMPLETION_COUNT_THEN_OK:
            return self.ok_seen
        return self.profile.completion == COMPLETION_COUNT

    def feed(self, line):
        if self.ok_seen:
            raise RecordError("BAD_RECORD", "line after completion OK")
        if line == "OK":
            if self.profile.completion != COMPLETION_COUNT_THEN_OK:
                raise RecordError("BAD_RECORD", "OK line not expected by profile")
            if len(self.records) != len(self.expected):
                raise RecordError("COUNT_MISMATCH",
                                  f"OK after {len(self.records)} of {len(self.expected)} records")
            self.ok_seen = True
            return
        rec = parse_record(line)
        if len(self.records) >= len(self.expected):
            raise RecordError("COUNT_MISMATCH", f"record beyond expected {len(self.expected)}")
        if self.records:
            prev = self.records[-1].frequency_hz
            if rec.frequency_hz == prev:
                raise RecordError("BAD_RECORD", f"duplicate frequency {rec.frequency_hz} Hz")
            if rec.frequency_hz < prev:
                raise RecordError("BAD_RECORD", f"frequency {rec.frequency_hz} Hz out of order")
        exp = self.expected[len(self.records)]
        if abs(rec.frequency_hz - exp) > self.profile.freq_tolerance_hz:
            raise RecordError("BAD_RECORD",
                              f"point {len(self.records)} at {rec.frequency_hz} Hz, expected "
                              f"{float(exp):.1f} Hz +-{self.profile.freq_tolerance_hz} (missing or unexpected point)")
        self.records.append(rec)


@dataclass
class TransactionResult:
    status: str
    reason: str
    detail: str
    steps: tuple
    frx_sent: bool
    records: list
    expected_count: object
    ver_reply: object
    acks: dict
    sweep_id: object
    started_s: float
    ended_s: float
    simulated: bool
    profile_id: str
    request: object = None
    unparsed_tail: list = field(default_factory=list)
    post_sweep_off: object = None     # set only by serial_adapter.post_sweep_off()

    @property
    def quarantined(self):
        return self.status in (PARTIAL, INVALID)


class Transaction:
    def __init__(self, *, transport, clock, profile, steps, request=None,
                 sweep_id=None, simulated=True):
        steps = tuple(steps)
        if not steps or list(steps) != sorted(steps, key=_ORDER.index):
            raise ValueError("steps out of order")
        if any(s in (FQ, SW, FRX) for s in steps) and request is None:
            raise ValueError("sweep steps need a request")
        if FRX in steps and not (FQ in steps and SW in steps):
            raise ValueError("frx requires fq and sw in the same transaction (AA-09)")
        if not profile.known():
            raise ValueError("unknown profile cannot run a transaction")
        self.transport = transport
        self.clock = clock
        self.profile = profile
        self.steps = steps
        self.request = request
        self.sweep_id = sweep_id
        self.simulated = simulated
        self.decoder = LineDecoder(profile.max_line)
        self.assembler = RecordAssembler(request, profile) if FRX in steps else None
        self.frx_sent = False
        self.writes = 0
        self.ver_reply = None
        self.acks = {VER: None, FQ: None, SW: None}
        self.result = None
        self._idx = -1
        self._phase = None
        self._started = clock.now()
        self._phase_start = self._started
        self._sent_at = None
        self._reply_ok = False
        self._t_frx = None
        self._last_rx = None
        self._precheck = steps[0] != SILENT

    @property
    def done(self):
        return self.result is not None

    @property
    def phase(self):
        return self._phase

    # -- internals ---------------------------------------------------------
    def _write(self, data, is_frx=False):
        if self.frx_sent:
            raise AssertionError("refusing to write after frx")
        if is_frx:
            # Marked before the write: a failed write may still have put the
            # bytes on the wire, so RF state is unknown from here on.
            self.frx_sent = True
        self.writes += 1
        self.transport.write(data)

    def _finish(self, reason, detail=""):
        if self.result is not None:
            return
        if reason == "OK":
            status = COMPLETE if FRX in self.steps else OK
        elif not self.frx_sent:
            status = NOT_RUN
        elif reason in ("TIMEOUT", "CANCELLED", "SESSION_LOST", "INTERLOCK_OPEN",
                        "ROUTE_UNKNOWN", "RF_UNKNOWN", "FAULT_LATCHED"):
            status = PARTIAL
        else:
            status = INVALID
        self.result = TransactionResult(
            status=status, reason=reason, detail=detail, steps=self.steps,
            frx_sent=self.frx_sent,
            records=list(self.assembler.records) if self.assembler else [],
            expected_count=len(self.assembler.expected) if self.assembler else None,
            ver_reply=self.ver_reply, acks=dict(self.acks), sweep_id=self.sweep_id,
            started_s=self._started, ended_s=self.clock.now(),
            simulated=self.simulated, profile_id=self.profile.profile_id,
            request=self.request)

    def _enter(self, idx):
        self._idx = idx
        now = self.clock.now()
        self._phase_start = now
        if idx >= len(self.steps):
            # Only non-sweep transactions get here; FRX stays in its phase.
            self._finish("OK")
            return
        self._phase = self.steps[idx]
        self._reply_ok = False
        try:
            if self._phase == VER:
                self._write(b"ver\r\n")
            elif self._phase == FQ:
                self._write(self.request.commands()[0])
            elif self._phase == SW:
                self._write(self.request.commands()[1])
            elif self._phase == FRX:
                self._t_frx = now
                self._last_rx = now
                self._write(self.request.commands()[2], is_frx=True)
        except TransportError as e:
            self._finish("SESSION_LOST", str(e))
        self._sent_at = now

    def _expected_reply(self):
        return self.profile.expected_ver if self._phase == VER else "OK"

    def _on_line(self, line):
        if self._phase in (VER, FQ, SW):
            if self._reply_ok:
                self._finish("ACK_MISMATCH", f"extra line after {self._phase} reply: {line!r}")
            elif line == self._expected_reply():
                self._reply_ok = True
                self.acks[self._phase] = line
                if self._phase == VER:
                    self.ver_reply = line
            else:
                reason = "UNKNOWN_PROFILE" if self._phase == VER else "ACK_MISMATCH"
                if self._phase == VER:
                    self.ver_reply = line
                self._finish(reason, f"{self._phase} reply {line!r}, expected {self._expected_reply()!r}")
        elif self._phase == FRX:
            try:
                self.assembler.feed(line)
            except RecordError as e:
                self._finish(e.reason, e.detail)
        else:
            self._finish("REPLAY", f"unsolicited line {line!r}")

    # -- public ------------------------------------------------------------
    def cancel(self, reason="CANCELLED", detail="cancelled by operator"):
        self._finish(reason, detail)

    def step(self):
        """Advance one poll. Returns True when the transaction has ended."""
        if self.done:
            return True
        now = self.clock.now()
        try:
            data = self.transport.read(4096)
        except TransportError as e:
            self._finish("SESSION_LOST", str(e))
            return True
        if data:
            self._last_rx = now
            if self._precheck or self._phase in (None, SILENT):
                self._finish("REPLAY", "bytes received before the first command")
                return True
            try:
                lines = self.decoder.feed(data)
            except DecodeError as e:
                for ln in e.partial_lines:
                    self._on_line(ln)
                    if self.done:
                        return True
                self._finish("BAD_RECORD" if self.frx_sent else "BAD_FRAME", e.detail)
                return True
            for ln in lines:
                self._on_line(ln)
                if self.done:
                    return True
        self._advance(now)
        if not self.done and not data:
            self.clock.wait(self.profile.poll_s)
        return self.done

    def _advance(self, now):
        if self._phase is None:
            if self._precheck:
                self._precheck = False
                self._enter(0)
            elif self.steps[0] == SILENT:
                self._enter(0)
            return
        p = self.profile
        if self._phase == SILENT:
            if now - self._phase_start >= p.silent_window_s:
                self._enter(self._idx + 1)
            return
        if self._phase in (VER, FQ, SW):
            if self._reply_ok:
                if self.decoder.pending():
                    self._finish("ACK_MISMATCH", f"bytes after {self._phase} reply")
                else:
                    self._enter(self._idx + 1)
            elif now - self._sent_at >= p.ack_deadline_s:
                self._finish("TIMEOUT", f"no {self._phase} reply within {p.ack_deadline_s} s")
            return
        if self._phase == FRX:
            a = self.assembler
            if a.complete:
                if now - self._last_rx >= p.post_completion_quiet_s:
                    if self.decoder.pending():
                        self._finish("BAD_RECORD", "unterminated bytes after last record")
                    else:
                        self._finish("OK")
                return
            if now - self._last_rx >= p.inter_record_s:
                self._finish("TIMEOUT", f"no data for {p.inter_record_s} s after "
                             f"{len(a.records)} of {len(a.expected)} records")
            elif now - self._t_frx >= p.transaction_s:
                self._finish("TIMEOUT", f"transaction deadline {p.transaction_s} s")


def run_to_end(tx, max_steps=1_000_000):
    """Step until done. The bound is a guard against a defect, not a deadline;
    the transaction's own deadlines end it first."""
    for _ in range(max_steps):
        if tx.step():
            return tx.result
    tx.cancel("TIMEOUT", "step bound reached")
    return tx.result
