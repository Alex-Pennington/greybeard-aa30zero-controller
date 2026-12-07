"""B04-off bench tool, offline. A fake serial object and a fake clock only:
no port is opened and gates are injected. Checks that `off` goes out once and
only after the trailing OK to frx, that nothing is written when OK never
arrives, and that the reply to `off` is recorded verbatim."""
import importlib.util
import json
import os
import unittest

from support import HOST, local_tmpdir

_spec = importlib.util.spec_from_file_location("bench_b04_off",
                                               os.path.join(HOST, "bench_b04_off.py"))
b04 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b04)

RECS = [b"14.000000,58.825234,-1.480794\r\n", b"14.500000,58.913628,-1.477532\r\n",
        b"15.000000,58.842029,-1.621352\r\n"]


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class FakeSerial:
    """Replies are scheduled at fake times; each read advances the clock 20 ms."""

    def __init__(self, clock, replies, noise=None):
        self.clock = clock
        self.replies = replies          # cmd bytes -> list of (delay_s, bytes)
        self.pending = []
        self.writes = []
        self.closed = False
        if noise:
            self.pending.append((0.5, noise))

    def read(self, n):
        self.clock.t += 0.02
        out = b""
        keep = []
        for t, data in sorted(self.pending, key=lambda p: p[0]):
            if t <= self.clock.t:
                out += data
            else:
                keep.append((t, data))
        self.pending = keep
        return out

    def write(self, data):
        self.writes.append(data)
        for d, reply in self.replies.get(data, []):
            self.pending.append((self.clock.t + d, reply))
        return len(data)

    def flush(self):
        pass

    def close(self):
        self.closed = True


def base_replies(frx=None, off=None):
    return {
        b"ver\r\n": [(0.02, b"AA-30 ZERO 150\r\n")],
        b"fq14500000\r\n": [(0.02, b"OK\r\n")],
        b"sw1000000\r\n": [(0.02, b"OK\r\n")],
        b"frx2\r\n": frx if frx is not None else [(0.08, RECS[0]), (0.16, RECS[1]),
                                                  (0.24, RECS[2] + b"OK\r\n")],
        b"off\r\n": off if off is not None else [(0.02, b"OK\r\n")],
    }


class B04OffTool(unittest.TestCase):
    def setUp(self):
        self._tmp = local_tmpdir()
        self.priv = os.path.join(self._tmp.name, "bench", "private")
        os.makedirs(os.path.join(self.priv, "approvals"))
        self.token = os.path.join(self.priv, "approvals", "B04-off.json")
        self.log = os.path.join(self.priv, "b04.jsonl")
        with open(self.token, "w") as f:
            json.dump(b04.TOKEN_REQUIRED, f)
        self.clock = Clock()

    def tearDown(self):
        self._tmp.cleanup()

    def run_tool(self, replies, noise=None, gates_ok=True):
        made = []

        def factory(**kw):
            self.assertEqual(kw["baudrate"], 38400)
            s = FakeSerial(self.clock, replies, noise)
            made.append(s)
            return s
        gates = lambda p: [("one_device", gates_ok, "fake")]
        code = b04.main(["x", "/dev/ttyACM0", self.token, self.log], serial_factory=factory,
                        gates=gates, clock=self.clock)
        summary = None
        if os.path.exists(self.log):
            with open(self.log) as f:
                summary = json.loads(f.read().splitlines()[-1])["summary"]
        return code, made, summary

    def test_off_sent_once_after_ok_and_reply_recorded(self):
        code, made, s = self.run_tool(base_replies())
        self.assertEqual(code, 0)
        self.assertEqual(made[0].writes, [b"ver\r\n", b"fq14500000\r\n", b"sw1000000\r\n",
                                          b"frx2\r\n", b"off\r\n"])
        self.assertTrue(made[0].closed)
        self.assertEqual((s["frx_end"], s["off_sent"], s["off_verdict"]),
                         ("trailing_ok", True, "OK"))
        self.assertEqual(s["off_reply"], ["OK\r\n"])
        self.assertEqual(s["count"], 3)
        self.assertFalse(s["rf_off_verified"])
        self.assertTrue(os.path.exists(self.token + ".used"))

    def test_off_error_reply_recorded_verbatim(self):
        code, made, s = self.run_tool(base_replies(off=[(0.02, b"ERROR\r\n")]))
        self.assertEqual(made[0].writes[-1], b"off\r\n")
        self.assertEqual((s["off_verdict"], s["off_reply"]), ("OTHER", ["ERROR\r\n"]))
        self.assertEqual(s["off_reply_hex"], b"ERROR\r\n".hex())

    def test_off_silence_recorded(self):
        code, made, s = self.run_tool(base_replies(off=[]))
        self.assertEqual((s["off_verdict"], s["off_end"]), ("SILENCE", "quiet"))
        self.assertEqual(made[0].writes.count(b"off\r\n"), 1)

    def test_off_read_ends_at_max_on_chatter(self):
        chatter = [(0.5 * i, b"x\r\n") for i in range(1, 60)]
        code, made, s = self.run_tool(base_replies(off=chatter))
        self.assertEqual(s["off_end"], "max")
        self.assertEqual(made[0].writes.count(b"off\r\n"), 1)

    def test_no_ok_sends_nothing_more(self):
        code, made, s = self.run_tool(base_replies(frx=[(0.08, r) for r in RECS]))
        self.assertEqual(code, 4)
        self.assertEqual(made[0].writes[-1], b"frx2\r\n")
        self.assertEqual((s["frx_end"], s["off_sent"]), ("quiet_without_ok", False))
        self.assertTrue(made[0].closed)

    def test_hard_deadline_without_ok(self):
        trickle = [(4.0 * i, b"14.000000,1,1\r\n") for i in range(1, 8)]
        code, made, s = self.run_tool(base_replies(frx=trickle))
        self.assertEqual((s["frx_end"], s["off_sent"]), ("hard_deadline_without_ok", False))
        self.assertEqual(made[0].writes[-1], b"frx2\r\n")

    def test_ack_failure_stops_before_frx(self):
        r = base_replies()
        r[b"fq14500000\r\n"] = [(0.02, b"ERROR\r\n")]
        code, made, s = self.run_tool(r)
        self.assertEqual(code, 1)
        self.assertEqual(made[0].writes, [b"ver\r\n", b"fq14500000\r\n"])

    def test_silent_window_bytes_abort(self):
        code, made, s = self.run_tool(base_replies(), noise=b"junk")
        self.assertEqual(code, 1)
        self.assertEqual(made[0].writes, [])

    def test_gate_failure_does_not_open_or_consume(self):
        code, made, s = self.run_tool(base_replies(), gates_ok=False)
        self.assertEqual(code, 3)
        self.assertEqual(made, [])
        self.assertTrue(os.path.exists(self.token))

    def test_token_single_use_and_exact(self):
        self.run_tool(base_replies())
        os.remove(self.log)
        code, made, _ = self.run_tool(base_replies())
        self.assertEqual((code, made), (3, []))
        bad = dict(b04.TOKEN_REQUIRED, ruling_option="Standing: manual, dummy load")
        with open(self.token, "w") as f:
            json.dump(bad, f)
        os.remove(self.token + ".used")
        code, made, _ = self.run_tool(base_replies())
        self.assertEqual((code, made), (3, []))

    def test_send_guard(self):
        log = []
        ser = FakeSerial(self.clock, base_replies(off=[]))
        b04.session(ser, self.clock, log)
        self.assertEqual(ser.writes.count(b"off\r\n"), 1)
        self.assertNotIn(b"on\r\n", ser.writes)


if __name__ == "__main__":
    unittest.main()
