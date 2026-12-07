"""Write-boundary command allow-list (CAPABILITY_SURVEY 3.5). Every write to a
transport, mock or real, passes one check that admits only `ver`, `off`,
`fq<digits>`, `sw<digits>` and `frx<digits>`, each CRLF-terminated, ASCII and
bounded, and refuses anything else before a byte goes out. Offline only: the
PySerialTransport case uses a stand-in port object, never pyserial."""
import ast
import os
import unittest

from support import BENCH_FW150, HOST, FakeClock, MockTransport, analyzer_for
from greybeard_aa30zero import allowlist
from greybeard_aa30zero import serial_adapter as sa
from greybeard_aa30zero.allowlist import CommandRefused, check_command
from greybeard_aa30zero.request import validate_request

ALLOWED = [b"ver\r\n", b"off\r\n", b"fq14500000\r\n", b"sw1000000\r\n", b"frx2\r\n",
           b"sw0\r\n", b"frx0\r\n", b"fq60000\r\n", b"fq30000000\r\n", b"frx100\r\n",
           b"fq123456789\r\n"]

REFUSED = [
    b"BOOTLOADER\r\n", b"bootloader\r\n", b"BOOTLOADER", b"on\r\n", b"ON\r\n",
    b"OFF\r\n", b"VER\r\n", b"FQ14500000\r\n", b"Frx2\r\n",
    b"FLASHE\r\n", b"FLASHW\r\n", b"FLASHS\r\n", b"FLASHR\r\n", b"FLASHH\r\n",
    b"FLASHFRX1\r\n", b"flashe\r\n", b"get\r\n", b"gt2\r\n", b"de1000\r\n", b"ph1\r\n",
    b"k1\r\n", b"am1\r\n", b"efrx2\r\n", b"fdb\r\n", b"ping\r\n",
    b"", b"\r\n", b"ver", b"ver\r", b"ver\n", b"ver\n\r", b"ver\r\n\r\n", b" ver\r\n",
    b"ver \r\n", b"ver\r\nver\r\n", b"ver\r\nBOOTLOADER\r\n", b"fq\r\n", b"sw\r\n",
    b"frx\r\n", b"fq-1\r\n", b"fq+1\r\n", b"fq1.5\r\n", b"fq1e6\r\n", b"fq 1\r\n",
    b"frx2\rBOOTLOADER\r\n", b"frx2\nBOOTLOADER\r\n", b"fq1\r\n2\r\n", b"fq1\x00\r\n",
    b"\x00ver\r\n", b"fq1234567890\r\n", b"frx" + b"1" * 40 + b"\r\n",
    "fq١٢\r\n".encode("utf-8"), "veré\r\n".encode("utf-8"),
    b"ver\xff\r\n", b"fq\xd9\xa1\r\n", b"off\r\noff\r\n",
]


def _bench_constants(name):
    """Bytes constants named CMD_* or COMMAND in a bench script, read with ast
    so the script (which imports pyserial at top level) is not executed."""
    with open(os.path.join(HOST, name), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            t = node.targets[0]
            if (isinstance(t, ast.Name) and (t.id.startswith("CMD_") or t.id == "COMMAND")
                    and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, bytes)):
                out[t.id] = node.value.value
    return out


class CheckCommand(unittest.TestCase):
    def test_allowed_forms_pass_unchanged(self):
        for cmd in ALLOWED:
            with self.subTest(cmd=cmd):
                self.assertEqual(check_command(cmd), cmd)
                buf = bytearray(cmd)
                got = check_command(buf)
                self.assertIs(type(got), bytes)     # an immutable copy is what goes out
                buf[:] = b"BOOTLOADER\r\n"
                self.assertEqual(got, cmd)

    def test_refused_forms_raise(self):
        for cmd in REFUSED:
            with self.subTest(cmd=cmd):
                with self.assertRaises(CommandRefused):
                    check_command(cmd)

    def test_non_bytes_refused(self):
        for cmd in ("ver\r\n", None, 1, ["ver\r\n"]):
            with self.subTest(cmd=cmd):
                with self.assertRaises(CommandRefused):
                    check_command(cmd)

    def test_length_bound(self):
        self.assertLessEqual(max(len(c) for c in ALLOWED), allowlist.MAX_COMMAND_BYTES)
        self.assertEqual(allowlist.MAX_COMMAND_BYTES, 16)
        with self.assertRaises(CommandRefused):
            check_command(b"fq" + b"9" * 10 + b"\r\n")

    def test_refusal_names_no_raw_bytes_beyond_bound(self):
        with self.assertRaises(CommandRefused) as cm:
            check_command(b"x" * 10_000)
        self.assertLess(len(str(cm.exception)), 200)

    def test_every_request_command_passes(self):
        # Every command the request builder can make, at the validator's edges.
        for c, s, n in ((14_500_000, 1_000_000, 2), (60_000 + 500, 1000, 1),
                        (15_000_000, 29_940_000, 2), (1_000_000, 0, 0)):
            try:
                req = validate_request(c, s, n, 50.0, BENCH_FW150)
            except Exception:
                continue
            for cmd in req.commands():
                self.assertEqual(check_command(cmd), cmd)

    def test_bench_script_bytes_pass(self):
        seen = {}
        for name in ("bench_b02_ver.py", "bench_b03_sweep.py", "bench_b04_off.py"):
            consts = _bench_constants(name)
            self.assertTrue(consts, name)
            for k, v in consts.items():
                with self.subTest(script=name, const=k):
                    self.assertEqual(check_command(v), v)
                seen[(name, k)] = v
        self.assertEqual(seen[("bench_b02_ver.py", "COMMAND")], b"ver\r\n")
        self.assertEqual(seen[("bench_b04_off.py", "CMD_OFF")], b"off\r\n")
        self.assertEqual(sa.CMD_OFF, b"off\r\n")
        self.assertEqual(check_command(sa.CMD_OFF), sa.CMD_OFF)


class MockBoundary(unittest.TestCase):
    def test_mock_refuses_before_anything_goes_out(self):
        clock = FakeClock()
        dev = analyzer_for(BENCH_FW150)
        tr = MockTransport(clock, dev)
        tr.open()
        for cmd in (b"BOOTLOADER\r\n", b"on\r\n", b"frx2\r\nBOOTLOADER\r\n", b"ver\xff\r\n"):
            with self.assertRaises(CommandRefused):
                tr.write(cmd)
        self.assertEqual(tr.writes, [])
        self.assertEqual([e for e in tr.trace if e["dir"] == "tx"], [])
        self.assertEqual(dev.commands, [])
        self.assertEqual(tr.write(b"ver\r\n"), 5)
        self.assertEqual(tr.writes, [b"ver\r\n"])

    def test_mock_refuses_even_when_closed(self):
        tr = MockTransport(FakeClock())
        with self.assertRaises(CommandRefused):
            tr.write(b"BOOTLOADER\r\n")


class _FakeSerial:
    """Stand-in for a pyserial port object; records what it is given."""

    def __init__(self):
        self.written = []

    def write(self, data):
        self.written.append(bytes(data))
        return len(data)

    def flush(self):
        pass


class RealBoundary(unittest.TestCase):
    def _transport(self):
        t = sa.PySerialTransport("/dev/ttyACM0", 38400)
        t._ser = _FakeSerial()          # never opened: no pyserial, no port
        t.is_open = True
        t._t0 = t._clock.now()
        return t

    def test_pyserial_transport_refuses_before_write(self):
        t = self._transport()
        for cmd in (b"BOOTLOADER\r\n", b"ON\r\n", b"on\r\n", b"ver\r\nver\r\n",
                    "off \r\n".encode("utf-8")):
            with self.assertRaises(CommandRefused):
                t.write(cmd)
        self.assertEqual(t._ser.written, [])
        self.assertEqual(t.trace, [])
        self.assertTrue(t.is_open)
        self.assertEqual(t.write(b"off\r\n"), 5)
        self.assertEqual(t._ser.written, [b"off\r\n"])

    def test_pyserial_transport_refuses_when_closed(self):
        t = sa.PySerialTransport("/dev/ttyACM0", 38400)
        with self.assertRaises(CommandRefused):
            t.write(b"BOOTLOADER\r\n")


if __name__ == "__main__":
    unittest.main()
