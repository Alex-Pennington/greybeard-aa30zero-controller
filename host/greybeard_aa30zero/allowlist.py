"""Command allow-list at the write boundary (CAPABILITY_SURVEY.md 3.5).

Defence in depth: the request builder already makes only the commands below,
and every transport write (MockTransport and PySerialTransport) also passes
`check_command()` before any byte goes out. It admits exactly:

    ver\\r\\n   off\\r\\n   fq<digits>\\r\\n   sw<digits>\\r\\n   frx<digits>\\r\\n

lower case, ASCII digits 0-9 only (1 to 9 of them), one command per write, at
most MAX_COMMAND_BYTES. Anything else, including BOOTLOADER, FLASH*, `on`,
upper case, an embedded CR or LF, a NUL or a non-ASCII byte, raises
CommandRefused. `off` is admitted because Ruling B covers it (DECISIONS
"Rulings A and B"); whether a caller may send it is decided above this layer.
"""

import re

MAX_COMMAND_BYTES = 16
_ALLOWED = re.compile(rb"(?:ver|off|(?:fq|sw|frx)[0-9]{1,9})\r\n")


class CommandRefused(Exception):
    """A write was refused by the allow-list; nothing was sent."""


def check_command(data):
    """Return `data` as bytes if it is one allowed command, else raise."""
    if not isinstance(data, (bytes, bytearray)):
        raise CommandRefused(f"refused write: not bytes ({type(data).__name__})")
    b = bytes(data)
    if len(b) > MAX_COMMAND_BYTES:
        raise CommandRefused(f"refused write: {len(b)} bytes exceeds {MAX_COMMAND_BYTES}")
    if _ALLOWED.fullmatch(b) is None:
        raise CommandRefused(f"refused write: {b[:MAX_COMMAND_BYTES]!r} is not an allowed command")
    return b
