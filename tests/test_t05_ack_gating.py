"""T05 - FQ/SW ACK missing, wrong or out of order: FRX not sent (AA-09)."""
import unittest

from support import BENCH_FW150, SIM_N_PLUS_1, frx_writes, one_sweep


class T05(unittest.TestCase):
    def assertNoFrx(self, res, tr, reason):
        self.assertEqual(res.reason, reason, res.detail)
        self.assertEqual(res.status, "NOT_RUN")
        self.assertFalse(res.frx_sent)
        self.assertEqual(frx_writes(tr), [])

    def test_fq_ack_missing(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, reply_override={"fq": []})
        self.assertNoFrx(res, tr, "TIMEOUT")
        self.assertEqual(tr.writes, [b"ver\r\n", b"fq1000000\r\n"])

    def test_sw_ack_missing(self):
        res, dev, tr = one_sweep(BENCH_FW150, reply_override={"sw": []})
        self.assertNoFrx(res, tr, "TIMEOUT")
        self.assertEqual(len(tr.writes), 3)

    def test_wrong_ack(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, reply_override={"fq": [(0.02, b"ERR\r\n")]})
        self.assertNoFrx(res, tr, "ACK_MISMATCH")
        res, dev, tr = one_sweep(SIM_N_PLUS_1, reply_override={"sw": [(0.02, b"ok\r\n")]})
        self.assertNoFrx(res, tr, "ACK_MISMATCH")

    def test_echo_counts_as_wrong(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1,
                                 reply_override={"fq": [(0.01, b"fq1000000\r\n"), (0.02, b"OK\r\n")]})
        self.assertNoFrx(res, tr, "ACK_MISMATCH")

    def test_extra_line_after_ack(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, reply_override={"fq": [(0.02, b"OK\r\nOK\r\n")]})
        self.assertNoFrx(res, tr, "ACK_MISMATCH")

    def test_partial_bytes_after_ack(self):
        res, dev, tr = one_sweep(SIM_N_PLUS_1, reply_override={"sw": [(0.02, b"OK\r\nO")]})
        self.assertNoFrx(res, tr, "ACK_MISMATCH")

    def test_out_of_order_unsolicited_ok_before_command(self):
        # an OK arriving during the silent window (before any command) is rejected
        res, dev, tr = one_sweep(SIM_N_PLUS_1, open_noise=b"OK\r\n")
        self.assertNoFrx(res, tr, "REPLAY")
        self.assertEqual(tr.writes, [])


if __name__ == "__main__":
    unittest.main()
