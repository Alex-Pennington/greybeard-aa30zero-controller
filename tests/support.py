"""Shared test helpers. Offline only: MockTransport, FakeClock, MockSafety.

No test opens a serial port, enumerates devices or touches the network.
Temporary files go under <worktree>/.tmp, never the system temp directory.
"""

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = os.path.join(ROOT, "host")
PKG = os.path.join(HOST, "greybeard_aa30zero")
LOCAL_TMP = os.path.join(ROOT, ".tmp")
if HOST not in sys.path:
    sys.path.insert(0, HOST)

from greybeard_aa30zero.analyzer import SyntheticAnalyzer, resistive  # noqa: E402
from greybeard_aa30zero.clock import FakeClock  # noqa: E402
from greybeard_aa30zero.profiles import (  # noqa: E402
    BENCH_FW150, COMPLETION_COUNT_THEN_OK, SIM_N, SIM_N_PLUS_1)
from greybeard_aa30zero.request import validate_request  # noqa: E402
from greybeard_aa30zero.safety import MockSafety, Observation, safe_bench  # noqa: E402
from greybeard_aa30zero.supervisor import Supervisor  # noqa: E402
from greybeard_aa30zero.transaction import (  # noqa: E402
    FULL_STEPS, Transaction, run_to_end)
from greybeard_aa30zero.transport import MockTransport  # noqa: E402

BOOT = "boot-A"


def local_tmpdir():
    os.makedirs(LOCAL_TMP, exist_ok=True)
    return tempfile.TemporaryDirectory(dir=LOCAL_TMP)


def analyzer_for(profile, **kw):
    kw.setdefault("ver", profile.expected_ver)
    kw.setdefault("count_mode", profile.count_mode)
    kw.setdefault("trailing_ok", profile.completion == COMPLETION_COUNT_THEN_OK)
    return SyntheticAnalyzer(**kw)


def rig(profile=SIM_N_PLUS_1, *, safety=None, chunk_size=None, disconnect_at=None,
        boot_id=BOOT, **analyzer_kw):
    clock = FakeClock()
    dev = analyzer_for(profile, **analyzer_kw)
    transport = MockTransport(clock, dev, chunk_size=chunk_size, disconnect_at=disconnect_at)
    sup = Supervisor(clock=clock, transport=transport, safety=safety or safe_bench(),
                     profile=profile, boot_id=boot_id)
    return sup, dev, transport, clock


def configured(profile=SIM_N_PLUS_1, center=1_000_000, span=200_000, points=2, z0=50.0,
               **kw):
    sup, dev, transport, clock = rig(profile, **kw)
    r = sup.configure(center, span, points, z0)
    assert r["ok"], r
    sup.run_until_idle()
    return sup, dev, transport, clock


def one_sweep(profile, center=1_000_000, span=200_000, points=2, z0=50.0, *,
              chunk_size=None, disconnect_at=None, **analyzer_kw):
    """Run one FULL transaction against a mock; returns (result, dev, transport)."""
    clock = FakeClock()
    dev = analyzer_for(profile, **analyzer_kw)
    transport = MockTransport(clock, dev, chunk_size=chunk_size, disconnect_at=disconnect_at)
    transport.open()
    req = validate_request(center, span, points, z0, profile)
    tx = Transaction(transport=transport, clock=clock, profile=profile, steps=FULL_STEPS,
                     request=req, sweep_id="t-1", simulated=True)
    res = run_to_end(tx)
    return res, dev, transport


def frx_writes(transport):
    return [w for w in transport.writes if w.lower().startswith(b"frx")]


def writes_after_frx(transport):
    seen = False
    after = []
    for w in transport.writes:
        if seen:
            after.append(w)
        if w.lower().startswith(b"frx"):
            seen = True
    return after
