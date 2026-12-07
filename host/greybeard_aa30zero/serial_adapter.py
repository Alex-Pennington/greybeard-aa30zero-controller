"""Real serial adapter: exactly one sweep per explicit call. ACTIVE RF.

This is the only module that imports pyserial, and it does so inside
PySerialTransport.open(), so importing this module touches no port and needs
no pyserial.

`run_real_sweep()` refuses to run without a per-run approval token, as
host/bench_b03_sweep.py does: the token must name this gate, the exact
stimulus and the owner's bench attestations, and it is consumed (renamed to
`<token>.used`) after the pre-open checks and before the port is opened, so a
second run needs a new token (order as bench_b03_sweep.py:362-373).
Then: the explicit port only (no enumeration), one open at
the profile's baud 8N1, a silent window, `ver`, `fq` and `sw` each needing its
OK, `frx` once and no further writes, strict parse and count check under
deadlines, close. It never sweeps on import or startup, and never loops,
schedules or retries. A refusal or failure is final for that token.
"""

import json
import os
import re
import subprocess

from .clock import MonotonicClock
from .profiles import BENCH_FW150
from .transaction import FULL_STEPS, Transaction, run_to_end
from .transport import TransportError

APPROVAL_GATE = "KIOSK_SWEEP"
EXPECTED_VID_PID = ("2341", "0043")      # BENCH_RECORD.md:21
_PORT_RE = re.compile(r"\A/dev/(ttyACM\d+|serial/by-id/[A-Za-z0-9_.:-]+)\Z")
_TOKEN_KEYS = {"gate", "approver", "date", "stimulus", "attestations", "note"}
_STIMULUS_KEYS = {"center_hz", "span_hz", "points_arg"}
_ATTESTATIONS = {
    "isolated_dummy_load": True,     # RF_PLAN.md:83
    "no_transmitter_path": True,     # RF_PLAN.md:84-85
    "operator_at_bench_can_unplug": True,   # RF_PLAN.md:88
}
_DATE_RE = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z")


class Refused(Exception):
    def __init__(self, reason, detail):
        super().__init__(f"{reason}: {detail}")
        self.reason = reason
        self.detail = detail


def check_token(tok, request):
    if not isinstance(tok, dict):
        raise Refused("APPROVAL_REQUIRED", "approval token is not a JSON object")
    extra = set(tok) - _TOKEN_KEYS
    if extra:
        raise Refused("APPROVAL_REQUIRED", f"approval token has unknown fields {sorted(extra)}")
    if tok.get("gate") != APPROVAL_GATE:
        raise Refused("APPROVAL_REQUIRED", f"approval token gate must be {APPROVAL_GATE!r}")
    if not isinstance(tok.get("approver"), str) or not tok["approver"].strip():
        raise Refused("APPROVAL_REQUIRED", "approval token names no approver")
    if not isinstance(tok.get("date"), str) or not _DATE_RE.match(tok["date"]):
        raise Refused("APPROVAL_REQUIRED", "approval token date must be YYYY-MM-DD")
    stim = tok.get("stimulus")
    want = {"center_hz": request.center_hz, "span_hz": request.span_hz,
            "points_arg": request.points_arg}
    if not isinstance(stim, dict) or set(stim) != _STIMULUS_KEYS or any(
            isinstance(stim[k], bool) or stim[k] != want[k] for k in _STIMULUS_KEYS):
        raise Refused("APPROVAL_REQUIRED", "approval token stimulus does not match this sweep")
    att = tok.get("attestations")
    if not isinstance(att, dict) or set(att) != set(_ATTESTATIONS) or any(
            att[k] is not True for k in _ATTESTATIONS):
        raise Refused("APPROVAL_REQUIRED", "approval token lacks the bench attestations")


def load_token(token_path, request):
    """Read and validate the token without consuming it."""
    if token_path is None:
        raise Refused("APPROVAL_REQUIRED", "no approval token given")
    used = token_path + ".used"
    if os.path.exists(used):
        raise Refused("APPROVAL_REQUIRED", f"{used} exists: this approval was already consumed")
    if not os.path.isfile(token_path):
        raise Refused("APPROVAL_REQUIRED", f"no approval token at {token_path}")
    try:
        with open(token_path, encoding="ascii") as f:
            tok = json.load(f)
    except (OSError, ValueError) as e:
        raise Refused("APPROVAL_REQUIRED", f"approval token unreadable: {e}")
    check_token(tok, request)
    return tok


def consume_token(token_path, request):
    """Validate, then rename to `.used` so it cannot be used again."""
    tok = load_token(token_path, request)
    used = token_path + ".used"
    try:
        os.rename(token_path, used)
    except OSError as e:
        raise Refused("APPROVAL_REQUIRED", f"approval token could not be consumed: {e}")
    return used, tok


def default_pre_open_checks(port):
    """Read-only checks; none opens the port. Returns [(name, ok, detail)]."""
    out = []
    name = os.path.basename(os.path.realpath(port))
    dev = os.path.realpath(f"/sys/class/tty/{name}/device/..")
    try:
        with open(os.path.join(dev, "idVendor")) as f:
            vid = f.read().strip()
        with open(os.path.join(dev, "idProduct")) as f:
            pid = f.read().strip()
    except OSError:
        vid = pid = "?"
    out.append(("vid_pid", (vid, pid) == EXPECTED_VID_PID, f"{vid}:{pid}"))
    try:
        r = subprocess.run(["fuser", port], capture_output=True, text=True, timeout=10)
        out.append(("no_holder", r.returncode == 1, (r.stdout + r.stderr).strip()))
    except (OSError, subprocess.SubprocessError) as e:
        out.append(("no_holder", False, str(e)))
    return out


class PySerialTransport:
    """pyserial transport. Constructed with the explicit port; opens once."""

    def __init__(self, port, baud):
        self.port = port
        self.baud = baud
        self.is_open = False
        self.opens = 0
        self.trace = []
        self._ser = None
        self._clock = MonotonicClock()
        self._t0 = None

    def _event(self, kind, data=None):
        e = {"t_s": round(self._clock.now() - self._t0, 6), "dir": kind}
        if data is not None:
            e["hex"] = data.hex()
        self.trace.append(e)

    def open(self):
        if self.opens:
            raise TransportError("this transport opens once")
        try:
            import serial  # pyserial: the only import of it in this package
        except ImportError as e:
            raise TransportError(f"pyserial not available: {e}")
        self._t0 = self._clock.now()
        self.opens += 1
        try:
            self._ser = serial.Serial(port=self.port, baudrate=self.baud, bytesize=8,
                                      parity="N", stopbits=1, timeout=0, xonxoff=False,
                                      rtscts=False, dsrdtr=False, exclusive=True)
        except (serial.SerialException, OSError, ValueError) as e:
            raise TransportError(f"open failed: {e}")
        self.is_open = True
        self._event("open")

    def read(self, max_bytes=4096):
        if not self.is_open:
            raise TransportError("transport not open")
        try:
            data = self._ser.read(max_bytes)
        except Exception as e:   # pyserial raises SerialException or OSError
            self.is_open = False
            raise TransportError(f"read failed: {e}")
        if data:
            self._event("rx", data)
        return data

    def write(self, data):
        if not self.is_open:
            raise TransportError("transport not open")
        try:
            n = self._ser.write(data)
            self._ser.flush()
        except Exception as e:
            self.is_open = False
            raise TransportError(f"write failed: {e}")
        self._event("tx", data)
        return n

    def close(self):
        if self._ser is not None and self.is_open:
            try:
                self._ser.close()
            finally:
                self.is_open = False
                self._event("close")


def execute_sweep(transport, clock, profile, request, *, simulated, sweep_id):
    """Open, run one FULL transaction, close. Shared by the real path and the
    simulated path; no retry on any outcome."""
    try:
        transport.open()
    except TransportError as e:
        tx = Transaction(transport=transport, clock=clock, profile=profile,
                         steps=FULL_STEPS, request=request, sweep_id=sweep_id,
                         simulated=simulated)
        tx.cancel("SESSION_LOST", str(e))
        return tx.result
    try:
        tx = Transaction(transport=transport, clock=clock, profile=profile,
                         steps=FULL_STEPS, request=request, sweep_id=sweep_id,
                         simulated=simulated)
        return run_to_end(tx)
    finally:
        transport.close()


class SerialSweepAdapter:
    """One instance runs at most one sweep. A second call is refused."""

    def __init__(self, port, approval_path, *, profile=BENCH_FW150,
                 transport_factory=None, clock=None, pre_open_checks=default_pre_open_checks):
        self.port = port
        self.approval_path = approval_path
        self.profile = profile
        self.transport_factory = transport_factory or (lambda p, b: PySerialTransport(p, b))
        self.clock = clock or MonotonicClock()
        self.pre_open_checks = pre_open_checks
        self.used = False
        self.transport = None
        self.checks = []

    def run_once(self, request, sweep_id="real-1"):
        if self.used:
            raise Refused("BAD_STATE", "this adapter has already run its one sweep")
        self.used = True
        if not self.profile.known() or self.profile.baud is None:
            raise Refused("UNKNOWN_PROFILE", "real sweeps need a known profile with a baud")
        if not isinstance(self.port, str) or not _PORT_RE.match(self.port):
            raise Refused("BAD_RANGE", "port must be an explicit /dev/ttyACMn or /dev/serial/by-id path")
        load_token(self.approval_path, request)           # refuse early, not consumed
        self.checks = list(self.pre_open_checks(self.port))
        failed = [c for c in self.checks if not c[1]]
        if failed:
            raise Refused("PRE_OPEN_CHECK", "; ".join(f"{n}: {d}" for n, _, d in failed))
        consume_token(self.approval_path, request)        # consumed before the open
        self.transport = self.transport_factory(self.port, self.profile.baud)
        return execute_sweep(self.transport, self.clock, self.profile, request,
                             simulated=False, sweep_id=sweep_id)
