"""Byte transports. MockTransport is the only transport used in tests.

A transport has open(), read(max_bytes) -> bytes (non-blocking, may be
empty), write(data) -> int and close(). It raises TransportError on a lost
link. Every write passes allowlist.check_command() first and raises
CommandRefused, with nothing sent, for anything outside the allow-list. MockTransport never touches hardware: it delivers bytes scheduled by a
synthetic device or injected by a test, at fake-clock times.
"""

import bisect

from .allowlist import check_command


class TransportError(Exception):
    """The link is gone or was never open."""


class MockTransport:
    def __init__(self, clock, device=None, chunk_size=None, disconnect_at=None,
                 max_pending=65536):
        self.clock = clock
        self.device = device
        self.chunk_size = chunk_size
        self.disconnect_at = disconnect_at
        self.max_pending = max_pending
        self.is_open = False
        self.opens = 0
        self.writes = []
        self.trace = []
        self._pending = []   # sorted list of (t, seq, bytes)
        self._seq = 0

    # -- test API -------------------------------------------------------
    def inject_at(self, t, data):
        """Deliver `data` at fake time `t` (absolute seconds)."""
        if not data:
            return
        pending = sum(len(p[2]) for p in self._pending)
        if pending + len(data) > self.max_pending:
            raise OverflowError("mock pending buffer bound exceeded")
        self._seq += 1
        bisect.insort(self._pending, (float(t), self._seq, bytes(data)))

    def disconnect_now(self):
        self.disconnect_at = self.clock.now()

    # -- transport API ---------------------------------------------------
    def _check_link(self):
        if self.disconnect_at is not None and self.clock.now() >= self.disconnect_at:
            if self.is_open:
                self.is_open = False
                self._event("disconnect")
            raise TransportError("link lost")
        if not self.is_open:
            raise TransportError("transport not open")

    def _event(self, kind, data=None):
        e = {"t_s": round(self.clock.now(), 6), "dir": kind}
        if data is not None:
            e["hex"] = data.hex()
        self.trace.append(e)

    def open(self):
        if self.disconnect_at is not None and self.clock.now() >= self.disconnect_at:
            raise TransportError("link lost")
        self.is_open = True
        self.opens += 1
        self._event("open")
        if self.device is not None and hasattr(self.device, "on_open"):
            for t, data in self.device.on_open(self.clock.now()):
                self.inject_at(t, data)

    def read(self, max_bytes=4096):
        self._check_link()
        now = self.clock.now()
        out = bytearray()
        limit = max_bytes if self.chunk_size is None else min(max_bytes, self.chunk_size)
        while self._pending and self._pending[0][0] <= now and len(out) < limit:
            t, seq, data = self._pending.pop(0)
            room = limit - len(out)
            if len(data) > room:
                out.extend(data[:room])
                self._pending.insert(0, (t, seq, data[room:]))
                break
            out.extend(data)
        if out:
            self._event("rx", bytes(out))
        return bytes(out)

    def write(self, data):
        data = check_command(data)      # allow-list first: refused bytes never go out
        self._check_link()
        self.writes.append(data)
        self._event("tx", data)
        if self.device is not None:
            for t, reply in self.device.receive(data, self.clock.now()):
                self.inject_at(t, reply)
        return len(data)

    def close(self):
        if self.is_open:
            self.is_open = False
            self._event("close")
