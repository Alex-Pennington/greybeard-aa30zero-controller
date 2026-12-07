#!/usr/bin/env python3
"""B02 bench tool: one identification session against the installed Uno bridge.

Scope is fixed by owner approval (2026-12-07, B01 and B02 only). The tool opens
the port once at 38400 8N1, stays silent for SILENCE_S, sends exactly
b"ver\\r\\n" once, reads for a bounded time, closes, and exits. It has no
retry, no loop over rates and no other command. It never sends fq, sw or frx.

Every received chunk is logged raw with a monotonic timestamp relative to the
instant before open(). Logs go to the path given on the command line, which
must be under bench/private/ (gitignored).

pyserial is used for this bench tool only; the M1 core stays stdlib-only.
"""

import json
import os
import sys
import time

import serial  # pyserial 3.5, distro package

BAUD = 38400
SILENCE_S = 3.0          # >= 2.5 s Uno bootloader window after DTR reset
QUIET_AFTER_LAST_S = 3.0
MAX_AFTER_SEND_S = 10.0
COMMAND = b"ver\r\n"     # the only bytes this tool ever writes
EXPECTED_VID_PID = ("2341", "0043")


def sysfs_vid_pid(tty_name):
    dev = os.path.realpath(f"/sys/class/tty/{tty_name}/device/..")
    with open(os.path.join(dev, "idVendor")) as f:
        vid = f.read().strip()
    with open(os.path.join(dev, "idProduct")) as f:
        pid = f.read().strip()
    return vid, pid


def main(argv):
    if len(argv) != 3:
        print("usage: bench_b02_ver.py /dev/ttyACMn <log-path-under-bench/private>")
        return 2
    port, log_path = argv[1], argv[2]
    if "/bench/private/" not in os.path.abspath(log_path):
        print("refusing: log path must be under bench/private/")
        return 2
    if sysfs_vid_pid(os.path.basename(port)) != EXPECTED_VID_PID:
        print("refusing: device is not 2341:0043")
        return 2
    if os.path.exists(log_path):
        print("refusing: log exists; this tool runs one session only")
        return 2

    events = []
    raw = bytearray()

    def rx(t0, ser):
        data = ser.read(4096)
        if data:
            t = time.monotonic() - t0
            raw.extend(data)
            events.append({"t_s": round(t, 6), "dir": "rx", "hex": data.hex()})
            return t
        return None

    t0 = time.monotonic()
    ser = serial.Serial(port=port, baudrate=BAUD, bytesize=8, parity="N",
                        stopbits=1, timeout=0.02, xonxoff=False,
                        rtscts=False, dsrdtr=False, exclusive=True)
    t_open = time.monotonic() - t0
    events.append({"t_s": round(t_open, 6), "dir": "open",
                   "baud": BAUD, "framing": "8N1"})
    try:
        while time.monotonic() - t0 < t_open + SILENCE_S:
            rx(t0, ser)
        n = ser.write(COMMAND)
        ser.flush()
        t_send = time.monotonic() - t0
        events.append({"t_s": round(t_send, 6), "dir": "tx",
                       "hex": COMMAND.hex(), "written": n})
        t_last = t_send
        while True:
            t = rx(t0, ser)
            if t is not None:
                t_last = t
            now = time.monotonic() - t0
            if now - t_last >= QUIET_AFTER_LAST_S or now - t_send >= MAX_AFTER_SEND_S:
                break
    finally:
        ser.close()
        events.append({"t_s": round(time.monotonic() - t0, 6), "dir": "close"})
        with open(log_path, "w") as f:
            for e in events:
                f.write(json.dumps(e) + "\n")
        with open(log_path + ".raw", "wb") as f:
            f.write(bytes(raw))
    for e in events:
        print(json.dumps(e))
    print("rx_total_bytes", len(raw))
    print("rx_repr", repr(bytes(raw)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
