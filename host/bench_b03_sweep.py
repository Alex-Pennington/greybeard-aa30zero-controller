#!/usr/bin/env python3
"""B03 bench tool: one fixed sweep of the AA-30.ZERO into a dummy load.

ACTIVE RF. `frx` makes the analyzer generate RF. This tool runs only with a
single-use approval token, and consumes the token before it opens the port.

Approval: Alex, 2026-12-07, in his words: "no need to be so worried, I have
used this device before. plese proceed. it i need to i wull unplug it."
He is the RF-off method (unplugging the Uno's USB). B04 independent RF-off
evidence was waived by him, not passed. See docs/RF_PLAN.md and
docs/DECISIONS.md.

One session, fixed bytes, at 38400 8N1:
    ver, fq14500000, sw1000000, frx2, each followed by CRLF.
Each command waits for its expected reply before the next is sent. A missing
or wrong reply stops all sending and closes the port. There is no retry, no
loop and no user-supplied value. Nothing is ever written after frx: send()
refuses once frx has gone out.

The raw log goes under bench/private/ (gitignored). pyserial is for bench
tools only; the M1 core stays stdlib-only.
"""

import json
import os
import re
import subprocess
import sys
import time
from decimal import Decimal, InvalidOperation

BAUD = 38400
SILENCE_S = 3.0                  # >= 2.5 s after the DTR reset of the Uno
ACK_DEADLINE_S = 2.0             # per ver/fq/sw reply (tool limit, not a device fact)
FRX_QUIET_S = 5.0                # inter-record deadline after frx
FRX_HARD_S = 20.0                # hard deadline from frx
MAX_LINE = 256
EXPECTED_VID_PID = ("2341", "0043")
EXPECTED_VER = "AA-30 ZERO 150"
ENUM_BASELINE = "2026-12-07 08:46:33"

CMD_VER = b"ver\r\n"
CMD_FQ = b"fq14500000\r\n"
CMD_SW = b"sw1000000\r\n"
CMD_FRX = b"frx2\r\n"
FRX_N = 2
F_LO, F_HI = Decimal("14.000000"), Decimal("15.000000")

RULING = ("no need to be so worried, I have used this device before. "
          "plese proceed. it i need to i wull unplug it.")
TOKEN_REQUIRED = {
    "gate": "B03",
    "record_id": "BR-2026-12-07-03",
    "relayed_by": "coordinator (ymir), from Alex's own message",
    "approver": "Alex",
    "date": "2026-12-07",
    "ruling": RULING,
    "stimulus": {"fq_hz": 14500000, "sw_hz": 1000000, "frx_n": 2},
}

REC_RE = re.compile(r"^(-?\d+\.\d+),(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)$")


class Abort(Exception):
    pass


def run_gates(port):
    """The four pre-open gates. Returns a list of (name, ok, detail)."""
    out = []
    ttys = [p for p in os.listdir("/dev") if p.startswith(("ttyACM", "ttyUSB"))]
    name = os.path.basename(port)
    dev = os.path.realpath(f"/sys/class/tty/{name}/device/..")
    try:
        vid = open(os.path.join(dev, "idVendor")).read().strip()
        pid = open(os.path.join(dev, "idProduct")).read().strip()
    except OSError:
        vid = pid = "?"
    out.append(("one_device", len(ttys) == 1 and (vid, pid) == EXPECTED_VID_PID,
                f"{ttys} {vid}:{pid}"))
    r = subprocess.run(["fuser", port], capture_output=True, text=True)
    out.append(("no_holder", r.returncode == 1, (r.stdout + r.stderr).strip()))
    r = subprocess.run(["mmcli", "-L"], capture_output=True, text=True)
    out.append(("no_modems", "No modems were found" in r.stdout + r.stderr,
                (r.stdout + r.stderr).strip()))
    r = subprocess.run(["journalctl", "-k", "--since", ENUM_BASELINE, "--no-pager"],
                       capture_output=True, text=True)
    hits = [l for l in r.stdout.splitlines() if "usb 1-10" in l or "ttyACM" in l]
    out.append(("no_reenumeration", r.returncode == 0 and not hits, f"{len(hits)} lines"))
    return out


def consume_token(token_path):
    """Validate the approval token, then rename it so it cannot be used again."""
    used = token_path + ".used"
    if os.path.exists(used):
        raise Abort(f"{used} exists: this approval was already consumed")
    if not os.path.isfile(token_path):
        raise Abort(f"no approval token at {token_path}")
    with open(token_path) as f:
        tok = json.load(f)
    for k, v in TOKEN_REQUIRED.items():
        if tok.get(k) != v:
            raise Abort(f"approval token field {k!r} does not match")
    os.rename(token_path, used)
    return used


def parse_record(line):
    """Strict F,R,X parse. Returns dict or raises ValueError."""
    m = REC_RE.match(line)
    if not m:
        raise ValueError("not three numeric fields")
    try:
        f, r, x = (Decimal(g) for g in m.groups())
    except InvalidOperation:
        raise ValueError("not decimal")
    if not all(v.is_finite() for v in (f, r, x)):
        raise ValueError("nonfinite")
    if not (F_LO <= f <= F_HI):
        raise ValueError("frequency outside 14.0-15.0 MHz")
    if not (Decimal(0) <= r <= Decimal(10000)):
        raise ValueError("R outside 0-10000 ohm")
    if not (Decimal(-10000) <= x <= Decimal(10000)):
        raise ValueError("X outside +-10000 ohm")
    return {"raw": line, "f_mhz": str(f), "r_ohm": str(r), "x_ohm": str(x)}


def session(ser, clock, log):
    """Run the fixed command sequence on an open port. Returns a summary dict."""
    t0 = clock()
    buf = bytearray()
    lines = []
    state = {"frx_sent": False}

    def ev(kind, **kw):
        log.append(dict(t_s=round(clock() - t0, 6), dir=kind, **kw))

    def pump():
        data = ser.read(4096)
        if data:
            ev("rx", hex=data.hex())
            buf.extend(data)
            while b"\n" in buf:
                i = buf.index(b"\n")
                raw = bytes(buf[:i + 1])
                del buf[:i + 1]
                lines.append((clock() - t0, raw))
            if len(buf) > MAX_LINE:
                raise Abort("line exceeds bound without terminator")
        return bool(data)

    def send(cmd):
        if state["frx_sent"]:
            raise AssertionError("refusing to write after frx")
        n = ser.write(cmd)
        ser.flush()
        ev("tx", hex=cmd.hex(), written=n)
        if cmd == CMD_FRX:
            state["frx_sent"] = True

    def expect_line(expected, deadline_s):
        start = clock()
        while clock() - start < deadline_s:
            pump()
            if lines:
                _, raw = lines.pop(0)
                if not raw.endswith(b"\r\n"):
                    raise Abort(f"reply not CRLF-terminated: {raw!r}")
                text = raw[:-2].decode("ascii", "replace")
                if text != expected:
                    raise Abort(f"expected {expected!r}, got {text!r}")
                if lines or buf:
                    raise Abort("extra bytes after reply")
                return
        raise Abort(f"no {expected!r} within {deadline_s} s")

    summary = {"aborted": None, "frx_sent": False, "records": [], "bad_lines": [],
               "trailing": [], "trailing_ok": False}
    try:
        while clock() - t0 < SILENCE_S:
            pump()
        if lines or buf:
            raise Abort("bytes received during silent window")
        send(CMD_VER)
        expect_line(EXPECTED_VER, ACK_DEADLINE_S)
        send(CMD_FQ)
        expect_line("OK", ACK_DEADLINE_S)
        send(CMD_SW)
        expect_line("OK", ACK_DEADLINE_S)
        send(CMD_FRX)
        summary["frx_sent"] = True
        t_frx = clock()
        t_last = t_frx
        while True:
            if pump():
                t_last = clock()
            now = clock()
            if now - t_last >= FRX_QUIET_S:
                summary["end"] = "quiet"
                break
            if now - t_frx >= FRX_HARD_S:
                summary["end"] = "hard_deadline"
                break
    except Abort as e:
        summary["aborted"] = str(e)
        ev("abort", reason=str(e))
    # Classify everything received after frx (only lines left over if frx was sent).
    if summary["frx_sent"]:
        prev = None
        for _, raw in lines:
            text = raw[:-2].decode("ascii", "replace") if raw.endswith(b"\r\n") else None
            if text is None:
                summary["bad_lines"].append({"raw_hex": raw.hex(), "why": "not CRLF"})
                continue
            if text == "OK":
                summary["trailing_ok"] = True
                summary["trailing"].append(text)
                continue
            if summary["trailing"]:
                summary["bad_lines"].append({"raw": text, "why": "after OK"})
                continue
            try:
                rec = parse_record(text)
            except ValueError as e:
                summary["bad_lines"].append({"raw": text, "why": str(e)})
                continue
            if prev is not None and Decimal(rec["f_mhz"]) <= prev:
                summary["bad_lines"].append({"raw": text, "why": "not increasing"})
                continue
            prev = Decimal(rec["f_mhz"])
            summary["records"].append(rec)
        if buf:
            summary["bad_lines"].append({"raw_hex": bytes(buf).hex(), "why": "unterminated"})
        n = len(summary["records"])
        summary["count"] = n
        # Both are valid: RigExpert's FRX10 example gives 11 rows (N+1); WB9RAA's
        # sketch on the same page says "frx3 returns 3 lines" (N).
        summary["profile_match"] = {FRX_N: "N", FRX_N + 1: "N+1"}.get(n, "COUNT_MISMATCH")
    return summary


def main(argv, serial_factory=None, gates=run_gates, clock=time.monotonic):
    if len(argv) != 4:
        print("usage: bench_b03_sweep.py /dev/ttyACMn <token-path> <log-path>; "
              "both paths under bench/private/")
        return 2
    port, token_path, log_path = argv[1:]
    for p in (token_path, log_path):
        if "/bench/private/" not in os.path.abspath(p):
            print(f"refusing: {p} is not under bench/private/")
            return 2
    if os.path.exists(log_path):
        print("refusing: log exists")
        return 2
    g = gates(port)
    for name, ok, detail in g:
        print(f"gate {name}: {'ok' if ok else 'FAIL'} ({detail})")
    if not all(ok for _, ok, _ in g):
        print("refusing: a pre-open gate failed")
        return 3
    try:
        used = consume_token(token_path)
    except (Abort, ValueError, OSError) as e:
        print(f"refusing: {e}")
        return 3
    print(f"approval token consumed -> {used}")
    if serial_factory is None:
        import serial  # pyserial 3.5, distro package
        serial_factory = serial.Serial
    log = []
    ser = serial_factory(port=port, baudrate=BAUD, bytesize=8, parity="N", stopbits=1,
                         timeout=0.02, xonxoff=False, rtscts=False, dsrdtr=False,
                         exclusive=True)
    log.append({"t_s": 0.0, "dir": "open", "baud": BAUD, "framing": "8N1"})
    try:
        summary = session(ser, clock, log)
    finally:
        ser.close()
        log.append({"dir": "close"})
    with open(log_path, "w") as f:
        for e in log:
            f.write(json.dumps(e) + "\n")
        f.write(json.dumps({"summary": summary}) + "\n")
    print(json.dumps(summary, indent=1))
    if summary["frx_sent"]:
        print("RF STATE UNKNOWN after frx: the owner is the RF-off method (unplug the Uno USB).")
    if summary["aborted"] is not None:
        return 1
    if summary["frx_sent"] and (summary["profile_match"] == "COUNT_MISMATCH"
                                or summary["bad_lines"]):
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
