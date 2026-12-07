"""Strict ASCII line decoder for the native protocol.

Every line must end in CR LF (BENCH_RECORD BR-2026-12-07-02: `ver` reply
CRLF-terminated; NATIVE_PROTOCOL.md:12). The body must be printable ASCII
(0x20-0x7E) and at most `max_line` bytes. A bare LF, a stray CR, a control or
non-ASCII byte, or an unterminated run longer than the bound is an error. The
buffer is bounded.
"""


class DecodeError(Exception):
    def __init__(self, detail, partial_lines=()):
        super().__init__(detail)
        self.detail = detail
        self.partial_lines = list(partial_lines)


class LineDecoder:
    def __init__(self, max_line=256):
        if max_line < 1:
            raise ValueError("max_line must be positive")
        self.max_line = max_line
        self._buf = bytearray()

    def pending(self):
        return len(self._buf)

    def feed(self, data):
        self._buf.extend(data)
        out = []
        while True:
            i = self._buf.find(b"\n")
            if i < 0:
                break
            raw = bytes(self._buf[:i + 1])
            del self._buf[:i + 1]
            if not raw.endswith(b"\r\n"):
                raise DecodeError("line ends in bare LF", out)
            body = raw[:-2]
            if len(body) > self.max_line:
                raise DecodeError(f"line of {len(body)} bytes exceeds bound {self.max_line}", out)
            for b in body:
                if not 0x20 <= b <= 0x7E:
                    raise DecodeError(f"byte 0x{b:02x} is not printable ASCII", out)
            out.append(body.decode("ascii"))
        if len(self._buf) > self.max_line + 1:   # body plus a CR awaiting its LF
            raise DecodeError("unterminated line exceeds bound", out)
        return out
