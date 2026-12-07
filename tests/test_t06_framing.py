"""T06 - chunked CRLF records, split bytes, bounded buffer (AA-06, AA-10)."""
import unittest

from support import BENCH_FW150, SIM_N_PLUS_1, one_sweep
from greybeard_aa30zero.decoder import DecodeError, LineDecoder


class T06Decoder(unittest.TestCase):
    def test_split_bytes_any_boundary(self):
        stream = b"14.000000,58.825234,-1.480794\r\nOK\r\n"
        for size in range(1, len(stream) + 1):
            d = LineDecoder()
            lines = []
            for i in range(0, len(stream), size):
                lines += d.feed(stream[i:i + size])
            self.assertEqual(lines, ["14.000000,58.825234,-1.480794", "OK"], size)
            self.assertEqual(d.pending(), 0)

    def test_cr_then_lf_in_separate_chunks(self):
        d = LineDecoder()
        self.assertEqual(d.feed(b"OK\r"), [])
        self.assertEqual(d.feed(b"\n"), ["OK"])

    def test_bare_lf_rejected(self):
        with self.assertRaises(DecodeError):
            LineDecoder().feed(b"OK\n")

    def test_stray_cr_and_non_ascii_rejected(self):
        for bad in (b"O\rK\r\n", b"\x00OK\r\n", b"\xe1OK\r\n", b"OK\t\r\n"):
            with self.assertRaises(DecodeError, msg=bad):
                LineDecoder().feed(bad)

    def test_bound_terminated_and_unterminated(self):
        d = LineDecoder(max_line=8)
        self.assertEqual(d.feed(b"12345678\r\n"), ["12345678"])
        with self.assertRaises(DecodeError):
            LineDecoder(max_line=8).feed(b"123456789\r\n")
        d = LineDecoder(max_line=8)
        d.feed(b"12345678\r")            # body + CR fits
        with self.assertRaises(DecodeError):
            LineDecoder(max_line=8).feed(b"1234567890")

    def test_lines_before_error_are_kept(self):
        with self.assertRaises(DecodeError) as cm:
            LineDecoder().feed(b"OK\r\nbad\n")
        self.assertEqual(cm.exception.partial_lines, ["OK"])


class T06Session(unittest.TestCase):
    def test_sweep_with_one_byte_chunks(self):
        for profile in (SIM_N_PLUS_1, BENCH_FW150):
            for chunk in (1, 2, 7):
                res, dev, tr = one_sweep(profile, chunk_size=chunk)
                self.assertEqual(res.status, "COMPLETE", (profile.profile_id, chunk, res.detail))
                self.assertEqual(len(res.records), 3)

    def test_oversize_record_line(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, frx_hook=lambda ls: ["1." + "0" * 300] + ls)
        self.assertEqual(res.status, "INVALID")
        self.assertEqual(res.reason, "BAD_RECORD")
        self.assertEqual(res.records, [])


if __name__ == "__main__":
    unittest.main()
