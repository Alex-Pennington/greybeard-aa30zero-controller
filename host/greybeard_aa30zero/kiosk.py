"""Kiosk-facing sweep: one sweep per invocation, JSON out.

`--simulate` runs the shared sweep path against MockTransport and a synthetic
analyzer on a fake clock. Without it, the sweep goes through
SerialSweepAdapter, which needs an explicit port and a per-run approval token.
"""

import datetime

from . import SCHEMA_VERSION
from .analyzer import B03_REQUEST, LOADS, SyntheticAnalyzer, b03_replay_analyzer
from .clock import FakeClock
from .export import UNCALIBRATED, metadata, record_rows, to_csv
from .profiles import BENCH_FW150, COMPLETION_COUNT_THEN_OK, get_profile
from .request import RequestError, validate_request
from .serial_adapter import Refused, SerialSweepAdapter, execute_sweep
from .transaction import RF_NOTICE
from .transport import MockTransport

EXIT_COMPLETE, EXIT_REFUSED, EXIT_USAGE, EXIT_BAD_DATA = 0, 1, 2, 4

NOT_SENT_NOTICE = ("frx was not sent by this run. RF state is still UNKNOWN while the "
                   "analyzer is powered (BENCH_RECORD.md:152).")


def simulated_transport(profile, load_name, clock):
    if load_name == "b03-replay":
        dev = b03_replay_analyzer(ver=profile.expected_ver, count_mode=profile.count_mode,
                                  trailing_ok=profile.completion == COMPLETION_COUNT_THEN_OK)
    else:
        dev = SyntheticAnalyzer(ver=profile.expected_ver, count_mode=profile.count_mode,
                                trailing_ok=profile.completion == COMPLETION_COUNT_THEN_OK,
                                load=LOADS[load_name])
    return MockTransport(clock, dev)


def build_output(result, profile, request, *, simulated, trace, calibration=UNCALIBRATED,
                 include_csv=False, utc_time=None):
    z0 = request.reference_ohm
    meta = metadata(result, z0, profile, session_id=None, calibration=calibration,
                    utc_time=utc_time)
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


def refused_output(reason, detail, *, simulated, request=None, profile=None, checks=None):
    return {
        "schema": f"greybeard-aa30zero/kiosk-sweep/{SCHEMA_VERSION}",
        "ok": False, "status": "REFUSED", "reason": reason, "detail": detail,
        "simulated": simulated, "frx_sent": False, "rf_state": "UNKNOWN",
        "notice": NOT_SENT_NOTICE,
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
                profile_id=None, load="50", port=None, approval=None,
                include_csv=False, transport_factory=None, pre_open_checks=None,
                clock=None):
    """Returns the output dict. Never raises for an operational refusal."""
    if simulate:
        profile = get_profile(profile_id or BENCH_FW150.profile_id)
    else:
        if profile_id not in (None, BENCH_FW150.profile_id):
            return refused_output("UNKNOWN_PROFILE",
                                  "real sweeps use the bench profile only", simulated=False)
        profile = BENCH_FW150
    try:
        request = validate_request(center_hz, span_hz, points_arg, reference_ohm, profile)
    except RequestError as e:
        return refused_output(e.reason, e.detail, simulated=simulate, profile=profile)
    if simulate:
        if load not in LOADS:
            return refused_output("BAD_RANGE", f"unknown load {load!r}", simulated=True,
                                  request=request, profile=profile)
        if load == "b03-replay" and (center_hz, span_hz, points_arg) != (
                B03_REQUEST["center_hz"], B03_REQUEST["span_hz"], B03_REQUEST["points_arg"]):
            return refused_output("BAD_RANGE", "b03-replay holds only the B03 stimulus "
                                  "(14500000, 1000000, 2)", simulated=True,
                                  request=request, profile=profile)
        clk = clock or FakeClock()
        transport = simulated_transport(profile, load, clk)
        result = execute_sweep(transport, clk, profile, request, simulated=True,
                               sweep_id="sim-1")
        return build_output(result, profile, request, simulated=True, trace=transport.trace,
                            include_csv=include_csv)
    kw = {}
    if transport_factory is not None:
        kw["transport_factory"] = transport_factory
    if pre_open_checks is not None:
        kw["pre_open_checks"] = pre_open_checks
    if clock is not None:
        kw["clock"] = clock
    adapter = SerialSweepAdapter(port, approval, profile=profile, **kw)
    try:
        result = adapter.run_once(request)
    except Refused as e:
        return refused_output(e.reason, e.detail, simulated=False, request=request,
                              profile=profile, checks=adapter.checks)
    utc = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    return build_output(result, profile, request, simulated=False,
                        trace=adapter.transport.trace, include_csv=include_csv, utc_time=utc)
