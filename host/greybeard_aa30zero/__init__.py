"""Greybeard AA-30.ZERO host reference model (M1).

Standard library only. The one exception is `serial_adapter`, the only module
that imports pyserial, and it imports it lazily, inside the real transport's
open(). Nothing in this package enumerates ports, schedules sweeps or retries.
"""

SCHEMA_VERSION = 1
