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

Standing approval is the alternative to the token. `config/local-standing-approval.json`
(gitignored, created only by the coordinator) must match one of two forms
exactly: Ruling A (2026-12-07, DECISIONS "Rulings A and B": bench, dummy load)
or Ruling C (2026-12-07, DECISIONS "Ruling C": bench standards, which widens
Ruling A). It is not consumed.

`fixture` names what is on the port: one of FIXTURES, default "dummy-load".
Ruling A and a per-run token accept only "dummy-load"; Ruling C accepts any of
the six. It is an operator label and attestation only: software cannot verify
what is connected, and the output says so (FIXTURE_NOTICE).

Every real run, per-run token or standing, takes the same non-blocking lock
on `config/local-sweep.lock` for the whole run, so two runs never overlap; a
held lock refuses with BUSY and nothing waits or retries. A token run takes it
after validating the token and before the pre-open checks, so BUSY never
consumes the token.

Optional post-sweep `off` (Ruling B, BENCH_RECORD BR-2026-12-07-04): off by
default. When asked for, `off` CRLF is written once, only after the sweep has
completed with its trailing OK (status COMPLETE), never mid-sweep, and the
reply is recorded verbatim. That `off` is acknowledged rests on one bench
observation. An OK to `off` is not evidence that RF stopped:
`rf_off_verified` is always false.
"""

import fcntl
import json
import os
import re
import subprocess

from .allowlist import check_command
from .clock import MonotonicClock
from .profiles import BENCH_FW150, COMPLETION_COUNT_THEN_OK
from .transaction import COMPLETE, FULL_STEPS, Transaction, run_to_end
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

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STANDING_APPROVAL_PATH = os.path.join(_REPO_ROOT, "config", "local-standing-approval.json")
SWEEP_LOCK_PATH = os.path.join(_REPO_ROOT, "config", "local-sweep.lock")

# Ruling A, recorded verbatim as the option Alex chose (DECISIONS "Rulings A and B").
STANDING_REQUIRED = {
    "kind": "standing-approval",
    "gate": "KIOSK_SWEEP_STANDING",
    "ruling": "Ruling A",
    "ruling_option": "Standing: manual, dummy load",
    "ruling_text": ("Any sweep a person triggers from the kiosk is approved while the "
                    "analyzer sits on the bench into a dummy load. One sweep per click: "
                    "no schedule, no loop, no retry. Antenna use stays out."),
    "ruling_date": "2026-12-07",
    "approver": "Alex",
    "relayed_by": "coordinator (ymir)",
    "attestation": "bench, dummy load, no antenna, no transmitter path",
}

# Ruling C, recorded verbatim as the option Alex chose (DECISIONS "Ruling C"). It widens
# Ruling A; a Ruling A file stays valid.
STANDING_REQUIRED_C = {
    "kind": "standing-approval",
    "gate": "KIOSK_SWEEP_STANDING",
    "ruling": "Ruling C",
    "ruling_option": "Extend to bench standards (Recommended)",
    "ruling_text": ("Standing approval also covers kiosk sweeps into an open, a short, a "
                    "50 \u03a9 load, or a coax with no far-end connection or with a resistor "
                    "on it. Still bench only, one sweep per click, never an antenna or "
                    "transmitter path."),
    "ruling_date": "2026-12-07",
    "approver": "Alex",
    "relayed_by": "coordinator (ymir)",
    "widens": "Ruling A",
    "attestation": "bench, standards or dummy load or bench coax, no antenna, "
                   "no transmitter path",
}
STANDING_FORMS = {"Ruling A": STANDING_REQUIRED, "Ruling C": STANDING_REQUIRED_C}

FIXTURES = ("dummy-load", "open", "short", "load", "coax-open", "coax-terminated")
DEFAULT_FIXTURE = "dummy-load"
FIXTURES_BY_RULING = {"Ruling A": ("dummy-load",), "Ruling C": FIXTURES}
TOKEN_FIXTURES = ("dummy-load",)      # the token attests isolated_dummy_load
FIXTURE_NOTICE = ("fixture is the operator's label and attestation only. Software cannot "
                  "verify what is connected to the analyzer port.")


def fixture_record(fixture, defaulted):
    return {"name": fixture, "defaulted": bool(defaulted), "verified_by_software": False,
            "notice": FIXTURE_NOTICE}


def check_fixture(fixture, allowed, under):
    if fixture not in FIXTURES:
        raise Refused("BAD_RANGE", f"unknown fixture {fixture!r}; one of {list(FIXTURES)}")
    if fixture not in allowed:
        raise Refused("APPROVAL_REQUIRED", f"fixture {fixture!r} is not covered by {under}, "
                      f"which accepts only {list(allowed)}")

CMD_OFF = b"off\r\n"
OFF_QUIET_S = 5.0        # tool limits, as bench_b04_off.py; not device facts
OFF_MAX_S = 20.0
OFF_EVIDENCE = ("BENCH_RECORD BR-2026-12-07-04: one observation, firmware 150 replied OK "
                "to off after a completed frx2. Not independent RF-off evidence.")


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


def load_standing(path):
    """Read and validate the standing-approval file. It is never consumed."""
    if not os.path.isfile(path):
        raise Refused("APPROVAL_REQUIRED", f"no standing approval at {path}")
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError) as e:
        raise Refused("APPROVAL_REQUIRED", f"standing approval unreadable: {e}")
    if not isinstance(doc, dict):
        raise Refused("APPROVAL_REQUIRED", "standing approval is not a JSON object")
    form = STANDING_FORMS.get(doc.get("ruling"))
    if form is None:
        raise Refused("APPROVAL_REQUIRED", "standing approval field 'ruling' does not match "
                      f"any of {sorted(STANDING_FORMS)}")
    extra = set(doc) - (set(form) | {"note"})
    if extra:
        raise Refused("APPROVAL_REQUIRED", f"standing approval has unknown fields {sorted(extra)}")
    for k, v in form.items():
        if doc.get(k) != v:
            raise Refused("APPROVAL_REQUIRED", f"standing approval field {k!r} does not match")
    return doc


class SweepLock:
    """Non-blocking exclusive flock; released on close or process exit."""

    def __init__(self, path):
        self.path = path
        self._f = None

    def acquire(self):
        try:
            self._f = open(self.path, "a")
        except OSError as e:
            raise Refused("BUSY", f"sweep lock {self.path} cannot be opened: {e}")
        try:
            fcntl.flock(self._f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self._f.close()
            self._f = None
            raise Refused("BUSY", "another sweep holds the sweep lock; nothing was sent")

    def release(self):
        if self._f is not None:
            try:
                fcntl.flock(self._f.fileno(), fcntl.LOCK_UN)
            finally:
                self._f.close()
                self._f = None


def post_sweep_off(transport, clock, result, profile):
    """Write `off` once after a COMPLETE sweep and record the reply verbatim.

    Never called mid-sweep: it refuses unless the sweep is COMPLETE under a
    profile whose completion is the trailing OK. No retry, no second write."""
    rec = {"requested": True, "sent": False, "reply": [], "reply_hex": "",
           "verdict": None, "end": None, "rf_off_verified": False,
           "evidence": OFF_EVIDENCE, "not_sent_reason": None}
    if result.status != COMPLETE or profile.completion != COMPLETION_COUNT_THEN_OK:
        rec["not_sent_reason"] = (f"sweep status {result.status}: off is sent only after a "
                                  "COMPLETE sweep with its trailing OK")
        return rec
    if not getattr(transport, "is_open", False):
        rec["not_sent_reason"] = "port not open"
        return rec
    try:
        transport.write(CMD_OFF)
    except TransportError as e:
        rec["sent"] = "UNKNOWN"
        rec["verdict"] = "SESSION_LOST"
        rec["not_sent_reason"] = str(e)
        return rec
    rec["sent"] = True
    got = bytearray()
    t_off = clock.now()
    t_last = t_off
    while True:
        try:
            data = transport.read(4096)
        except TransportError as e:
            rec["end"] = f"SESSION_LOST: {e}"
            break
        now = clock.now()
        if data:
            got.extend(data)
            t_last = now
            if len(got) > profile.max_line * 4:
                rec["end"] = "overflow"
                break
        elif now - t_last >= OFF_QUIET_S:
            rec["end"] = "quiet"
            break
        if now - t_off >= OFF_MAX_S:
            rec["end"] = "max"
            break
        if not data:
            clock.wait(profile.poll_s)
    raw = bytes(got)
    rec["reply_hex"] = raw.hex()
    rec["reply"] = [ln.decode("ascii", "backslashreplace") for ln in raw.splitlines(keepends=True)]
    if not raw:
        rec["verdict"] = "SILENCE"
    elif raw == b"OK\r\n":
        rec["verdict"] = "OK"
    else:
        rec["verdict"] = "OTHER"
    return rec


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
        data = check_command(data)      # allow-list first: refused bytes never go out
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


def execute_sweep(transport, clock, profile, request, *, simulated, sweep_id,
                  off_after_sweep=False):
    """Open, run one FULL transaction, optionally send `off` once after a
    COMPLETE sweep, close. Shared by the real path and the simulated path; no
    retry on any outcome."""
    try:
        transport.open()
    except TransportError as e:
        tx = Transaction(transport=transport, clock=clock, profile=profile,
                         steps=FULL_STEPS, request=request, sweep_id=sweep_id,
                         simulated=simulated)
        tx.cancel("SESSION_LOST", str(e))
        if off_after_sweep:
            tx.result.post_sweep_off = post_sweep_off(transport, clock, tx.result, profile)
        return tx.result
    try:
        tx = Transaction(transport=transport, clock=clock, profile=profile,
                         steps=FULL_STEPS, request=request, sweep_id=sweep_id,
                         simulated=simulated)
        result = run_to_end(tx)
        if off_after_sweep:
            result.post_sweep_off = post_sweep_off(transport, clock, result, profile)
        return result
    finally:
        transport.close()


class SerialSweepAdapter:
    """One instance runs at most one sweep. A second call is refused.

    Approval is either `approval_path` (per-run token, consumed) or
    `standing_path` (Ruling A or Ruling C standing file, not consumed), never
    both. Both kinds take the sweep lock at `lock_path`. `fixture` is the
    operator's label for what is on the port; None means DEFAULT_FIXTURE."""

    def __init__(self, port, approval_path, *, profile=BENCH_FW150,
                 transport_factory=None, clock=None, pre_open_checks=default_pre_open_checks,
                 standing_path=None, lock_path=SWEEP_LOCK_PATH, off_after_sweep=False,
                 fixture=None):
        self.port = port
        self.fixture_defaulted = fixture is None
        self.fixture = DEFAULT_FIXTURE if fixture is None else fixture
        self.approval_path = approval_path
        self.standing_path = standing_path
        self.lock_path = lock_path
        self.off_after_sweep = bool(off_after_sweep)
        self.approval_basis = {"kind": "standing" if standing_path else "per-run-token",
                               "accepted": False}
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
        if self.standing_path is not None:
            if self.approval_path is not None:
                raise Refused("APPROVAL_REQUIRED", "give a per-run token or the standing "
                              "approval, not both")
            return self._run_standing(request, sweep_id)
        tok = load_token(self.approval_path, request)     # refuse early, not consumed
        check_fixture(self.fixture, TOKEN_FIXTURES, "a per-run token")   # before the lock
        lock = SweepLock(self.lock_path)                  # BUSY leaves the token unused
        lock.acquire()
        try:
            self.checks = list(self.pre_open_checks(self.port))
            failed = [c for c in self.checks if not c[1]]
            if failed:
                raise Refused("PRE_OPEN_CHECK", "; ".join(f"{n}: {d}" for n, _, d in failed))
            used, _ = consume_token(self.approval_path, request)   # consumed before the open
            self.approval_basis = {"kind": "per-run-token", "accepted": True,
                                   "gate": tok["gate"], "approver": tok["approver"],
                                   "date": tok["date"], "attestations": tok["attestations"],
                                   "consumed_to": used, "lock": self.lock_path,
                                   "ruling": None,
                                   "fixture": fixture_record(self.fixture,
                                                             self.fixture_defaulted)}
            self.transport = self.transport_factory(self.port, self.profile.baud)
            return execute_sweep(self.transport, self.clock, self.profile, request,
                                 simulated=False, sweep_id=sweep_id,
                                 off_after_sweep=self.off_after_sweep)
        finally:
            lock.release()

    def _run_standing(self, request, sweep_id):
        doc = load_standing(self.standing_path)
        check_fixture(self.fixture, FIXTURES_BY_RULING[doc["ruling"]], doc["ruling"])
        lock = SweepLock(self.lock_path)
        lock.acquire()
        try:
            self.checks = list(self.pre_open_checks(self.port))
            failed = [c for c in self.checks if not c[1]]
            if failed:
                raise Refused("PRE_OPEN_CHECK", "; ".join(f"{n}: {d}" for n, _, d in failed))
            self.approval_basis = {"kind": "standing", "accepted": True,
                                   "ruling": doc["ruling"],
                                   "ruling_option": doc["ruling_option"],
                                   "ruling_date": doc["ruling_date"],
                                   "approver": doc["approver"],
                                   "relayed_by": doc["relayed_by"],
                                   "attestation": doc["attestation"],
                                   "file": self.standing_path, "lock": self.lock_path,
                                   "fixture": fixture_record(self.fixture,
                                                             self.fixture_defaulted)}
            if "widens" in doc:
                self.approval_basis["widens"] = doc["widens"]
            self.transport = self.transport_factory(self.port, self.profile.baud)
            return execute_sweep(self.transport, self.clock, self.profile, request,
                                 simulated=False, sweep_id=sweep_id,
                                 off_after_sweep=self.off_after_sweep)
        finally:
            lock.release()
