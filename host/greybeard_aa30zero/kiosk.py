"""Kiosk-facing sweep: one sweep per invocation, JSON out.

`--simulate` runs the shared sweep path against MockTransport and a synthetic
analyzer on a fake clock. Without it, the sweep goes through
SerialSweepAdapter, which needs an explicit port and either a per-run approval
token or the standing approval (Ruling A or Ruling C). Every output carries
`approval_basis`. A real run's `fixture` (default "dummy-load") is an operator
label recorded in `approval_basis.fixture` and `metadata.fixture`; software
cannot verify it. `off_after_sweep` (default off) sends `off` once after a
COMPLETE sweep (Ruling B; BENCH_RECORD BR-2026-12-07-04).
"""

import datetime

from . import SCHEMA_VERSION
from .analyzer import B03_REQUEST, LOADS, SyntheticAnalyzer, b03_replay_analyzer
from .clock import FakeClock
from .export import UNCALIBRATED, metadata, record_rows, to_csv
from .profiles import BENCH_FW150, COMPLETION_COUNT_THEN_OK, get_profile
from .request import RequestError, validate_request
from .serial_adapter import (STANDING_APPROVAL_PATH, SWEEP_LOCK_PATH, Refused,
                             SerialSweepAdapter, execute_sweep)
from .transaction import RF_NOTICE
from .transport import MockTransport

EXIT_COMPLETE, EXIT_REFUSED, EXIT_USAGE, EXIT_BAD_DATA = 0, 1, 2, 4

NOT_SENT_NOTICE = ("frx was not sent by this run. RF state is still UNKNOWN while the "
                   "analyzer is powered (BENCH_RECORD.md:152).")

SIMULATION_BASIS = {"kind": "simulation", "accepted": True,
                    "detail": "mock transport only: no port, no RF, no approval needed"}


def simulated_transport(profile, load_name, clock):
    off_ok = profile.profile_id == BENCH_FW150.profile_id     # BR-2026-12-07-04
    if load_name == "b03-replay":
        dev = b03_replay_analyzer(ver=profile.expected_ver, count_mode=profile.count_mode,
                                  trailing_ok=profile.completion == COMPLETION_COUNT_THEN_OK,
                                  off_ok=off_ok)
    else:
        dev = SyntheticAnalyzer(ver=profile.expected_ver, count_mode=profile.count_mode,
                                trailing_ok=profile.completion == COMPLETION_COUNT_THEN_OK,
                                load=LOADS[load_name], off_ok=off_ok)
    return MockTransport(clock, dev)


def build_output(result, profile, request, *, simulated, trace, approval_basis,
                 calibration=UNCALIBRATED, include_csv=False, utc_time=None):
    z0 = request.reference_ohm
    meta = metadata(result, z0, profile, session_id=None, calibration=calibration,
                    utc_time=utc_time)
    if "fixture" in approval_basis:
        meta["fixture"] = approval_basis["fixture"]
        meta["approval_ruling"] = approval_basis.get("ruling")
    out = {
        "schema": f"greybeard-aa30zero/kiosk-sweep/{SCHEMA_VERSION}",
        "ok": result.status == "COMPLETE",
        "status": result.status,
        "reason": result.reason,
        "detail": result.detail,
        "simulated": simulated,
        "frx_sent": result.frx_sent,
        "rf_state": "UNKNOWN",
        "notice": RF_NOTICE if result.frx_sent else NOT_SENT_NOTICE,
        "approval_basis": approval_basis,
        "post_sweep_off": result.post_sweep_off,
        "request": request.as_dict(),
        "profile": profile.summary(),
        "validity": {
            "simulated": simulated,
            "completion": result.status,
            "complete": result.status == "COMPLETE",
            "partial": result.status == "PARTIAL",
            "quarantined": result.quarantined,
            "calibration": calibration.status,
            "calibrated": calibration.status == "CALIBRATED",
            "profile_hardware_verified": profile.hardware_verified,
            "count_expected": result.expected_count,
            "count_received": len(result.records),
            "reference_ohm": z0,
            "transmitter_permission": False,
        },
        "records": record_rows(result, z0),
        "metadata": meta,
        "trace": trace,
    }
    if include_csv:
        out["csv"] = to_csv(result, z0, calibration)
    return out


def refused_output(reason, detail, *, simulated, approval_basis, request=None, profile=None,
                   checks=None):
    return {
        "schema": f"greybeard-aa30zero/kiosk-sweep/{SCHEMA_VERSION}",
        "ok": False, "status": "REFUSED", "reason": reason, "detail": detail,
        "simulated": simulated, "frx_sent": False, "rf_state": "UNKNOWN",
        "notice": NOT_SENT_NOTICE,
        "approval_basis": approval_basis,
        "post_sweep_off": None,
        "request": request.as_dict() if request else None,
        "profile": profile.summary() if profile else None,
        "pre_open_checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in (checks or [])],
        "records": [],
    }


def exit_code(out):
    if out["status"] == "COMPLETE":
        return EXIT_COMPLETE
    if out["status"] in ("REFUSED", "NOT_RUN"):
        return EXIT_REFUSED
    return EXIT_BAD_DATA


def kiosk_sweep(*, center_hz, span_hz, points_arg, reference_ohm=50.0, simulate=False,
                profile_id=None, load="50", port=None, approval=None, standing=False,
                standing_path=None, lock_path=None, off_after_sweep=False,
                fixture=None, include_csv=False, transport_factory=None, pre_open_checks=None,
                clock=None):
    """Returns the output dict. Never raises for an operational refusal.

    `standing=True` uses the standing approval at `standing_path` (default
    config/local-standing-approval.json) instead of a per-run token. `fixture`
    applies to real runs only; None means "dummy-load"."""
    if simulate:
        basis = dict(SIMULATION_BASIS)
    else:
        basis = {"kind": "standing" if standing else "per-run-token", "accepted": False}
    if simulate:
        profile = get_profile(profile_id or BENCH_FW150.profile_id)
    else:
        if profile_id not in (None, BENCH_FW150.profile_id):
            return refused_output("UNKNOWN_PROFILE",
                                  "real sweeps use the bench profile only", simulated=False,
                                  approval_basis=basis)
        profile = BENCH_FW150
    if simulate and fixture is not None:
        return refused_output("BAD_RANGE", "fixture applies to real sweeps only; a simulated "
                              "sweep uses load", simulated=True, approval_basis=basis)
    try:
        request = validate_request(center_hz, span_hz, points_arg, reference_ohm, profile)
    except RequestError as e:
        return refused_output(e.reason, e.detail, simulated=simulate, profile=profile,
                              approval_basis=basis)
    if simulate:
        if load not in LOADS:
            return refused_output("BAD_RANGE", f"unknown load {load!r}", simulated=True,
                                  request=request, profile=profile, approval_basis=basis)
        if load == "b03-replay" and (center_hz, span_hz, points_arg) != (
                B03_REQUEST["center_hz"], B03_REQUEST["span_hz"], B03_REQUEST["points_arg"]):
            return refused_output("BAD_RANGE", "b03-replay holds only the B03 stimulus "
                                  "(14500000, 1000000, 2)", simulated=True,
                                  request=request, profile=profile, approval_basis=basis)
        clk = clock or FakeClock()
        transport = simulated_transport(profile, load, clk)
        result = execute_sweep(transport, clk, profile, request, simulated=True,
                               sweep_id="sim-1", off_after_sweep=off_after_sweep)
        return build_output(result, profile, request, simulated=True, trace=transport.trace,
                            approval_basis=basis, include_csv=include_csv)
    kw = {}
    if transport_factory is not None:
        kw["transport_factory"] = transport_factory
    if pre_open_checks is not None:
        kw["pre_open_checks"] = pre_open_checks
    if clock is not None:
        kw["clock"] = clock
    kw["lock_path"] = lock_path or SWEEP_LOCK_PATH       # every real run takes the lock
    if standing:
        kw["standing_path"] = standing_path or STANDING_APPROVAL_PATH
    adapter = SerialSweepAdapter(port, approval, profile=profile,
                                 off_after_sweep=off_after_sweep, fixture=fixture, **kw)
    try:
        result = adapter.run_once(request)
    except Refused as e:
        return refused_output(e.reason, e.detail, simulated=False, request=request,
                              profile=profile, checks=adapter.checks,
                              approval_basis=adapter.approval_basis)
    utc = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    return build_output(result, profile, request, simulated=False,
                        trace=adapter.transport.trace, approval_basis=adapter.approval_basis,
                        include_csv=include_csv, utc_time=utc)
