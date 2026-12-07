"""`analyze` subcommand: offline analysis of saved sweeps (docs/ANALYSIS.md).

Reads files a person already saved and prints one JSON object on stdout. It
never opens a port, never starts a sweep and writes no file: a calibration or a
baseline is printed, and the operator saves it.

Exit codes: 0 OK; 1 REFUSED (the analysis declined: mismatched grids, singular
calibration, incomplete input, ...); 2 usage error.
"""

import datetime
import hashlib
import json

from . import SCHEMA_VERSION
from . import baseline as bl
from . import cable, calibration, channels, impedance, synth, tdr
from .sweepdata import AnalysisError, load_sweep, provenance_summary, read_bounded

SCHEMA = f"greybeard-aa30zero/analysis/{SCHEMA_VERSION}"
EXIT_OK, EXIT_REFUSED = 0, 1


def dumps(obj):
    """JSON without NaN or Infinity (raises ValueError if one slipped through)."""
    return json.dumps(obj, allow_nan=False, sort_keys=True)


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _reject_constant(name):
    raise AnalysisError("BAD_INPUT", f"JSON constant {name} is not allowed")


def _load_json(path):
    data = read_bounded(path)
    try:
        return json.loads(data.decode("utf-8"), parse_constant=_reject_constant), \
            hashlib.sha256(data).hexdigest()
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise AnalysisError("BAD_INPUT", f"{path}: not valid JSON ({e})")


def add_parser(sub):
    a = sub.add_parser("analyze", help="offline analysis of saved sweeps (no port, no RF)")
    asub = a.add_subparsers(dest="analysis", required=True)

    def common(p, z0=True, cal=True):
        if z0:
            p.add_argument("--reference-ohm", type=float, default=50.0)
        if cal:
            p.add_argument("--cal", help="SOL calibration file from `analyze cal-build`")

    p = asub.add_parser("metrics", help="U01/U03 per-point table, min SWR, resonance, bandwidth")
    p.add_argument("--input", required=True)
    p.add_argument("--swr-threshold", type=float, default=impedance.DEFAULT_SWR_THRESHOLD)
    common(p)

    p = asub.add_parser("cal-build", help="U04 error terms from open, short and load sweeps")
    p.add_argument("--open", required=True)
    p.add_argument("--short", required=True)
    p.add_argument("--load", required=True)
    p.add_argument("--load-ohm", type=float, default=None,
                   help="measured resistance of the load standard (default: ideal, = reference)")
    p.add_argument("--plane", required=True, help="where the standards were connected")
    common(p, cal=False)

    for name, hlp in (("channels-plan", "U02 sweep requests, one per channel (planning only)"),
                      ("channels-eval", "U02 per-channel SWR from saved sweeps")):
        p = asub.add_parser(name, help=hlp)
        g = p.add_mutually_exclusive_group(required=True)
        g.add_argument("--channels", help="file: one integer Hz per line (private, not in Git)")
        g.add_argument("--freq-hz", help="comma-separated integer Hz")
        if name == "channels-plan":
            p.add_argument("--span-hz", type=int, required=True)
            p.add_argument("--points", type=int, default=2)
            common(p, cal=False)
        else:
            p.add_argument("--input", action="append", required=True)
            p.add_argument("--swr-limit", type=float, default=None)
            common(p)

    p = asub.add_parser("baseline-save", help="U05 print a baseline from a sweep")
    p.add_argument("--input", required=True)
    p.add_argument("--label", required=True)

    p = asub.add_parser("baseline-compare", help="U05 point-by-point comparison")
    p.add_argument("--baseline", required=True)
    p.add_argument("--input", required=True)
    p.add_argument("--tol-gamma", type=float, required=True)
    p.add_argument("--tol-r", type=float, default=None)
    p.add_argument("--tol-x", type=float, default=None)
    p.add_argument("--tol-swr", type=float, default=None)
    common(p)

    p = asub.add_parser("cable", help="U06/U08 length or VF from resonances, loss")
    p.add_argument("--input", required=True)
    p.add_argument("--end", choices=["open", "short"], required=True)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--length-m", type=float, default=None)
    g.add_argument("--vf", type=float, default=None)
    p.add_argument("--line-ohm", type=float, default=None,
                   help="cable Z0 to reference the loss to (default: the reference)")
    common(p)

    p = asub.add_parser("z0", help="U09 characteristic impedance")
    p.add_argument("--open")
    p.add_argument("--short")
    p.add_argument("--terminated")
    p.add_argument("--termination-ohm", type=float, default=None)
    common(p)

    p = asub.add_parser("tdr", help="U10 TDR / distance to fault (low resolution)")
    p.add_argument("--input", required=True)
    p.add_argument("--vf", type=float, default=None)
    p.add_argument("--window", choices=tdr.WINDOWS, default="hann")
    p.add_argument("--mode", choices=["auto", "bandpass", "lowpass"], default="auto")
    p.add_argument("--no-trace", action="store_true")
    common(p)

    p = asub.add_parser("tdr-plan", help="U10 harmonic-grid sweep request (planning only)")
    p.add_argument("--points", type=int, required=True)

    p = asub.add_parser("synth", help="labelled synthetic sweep for tests and docs (no device)")
    p.add_argument("--kind", required=True,
                   choices=["rlc", "line", "sol-open", "sol-short", "sol-load", "sol-dut"])
    p.add_argument("--center-hz", type=int, required=True)
    p.add_argument("--span-hz", type=int, required=True)
    p.add_argument("--points", type=int, required=True)
    p.add_argument("--r-ohm", type=float, default=50.0)
    p.add_argument("--l-h", type=float, default=0.0)
    p.add_argument("--c-f", type=float, default=0.0)
    p.add_argument("--line-ohm", type=float, default=50.0)
    p.add_argument("--length-m", type=float, default=10.0)
    p.add_argument("--vf", type=float, default=0.66)
    p.add_argument("--loss-db-per-m", type=float, default=0.0)
    p.add_argument("--termination", default="open", help="open, short or a resistance in ohm")
    return a


def _envelope(name, result, inputs, cal_summary=None, simulated=None):
    return {"schema": SCHEMA, "analysis": name, "status": "OK", "reason": "OK", "detail": None,
            "offline": True, "frx_sent": False, "transmitter_permission": False,
            "simulated": simulated, "inputs": inputs,
            "calibration": {"status": "CALIBRATED" if cal_summary else "UNCALIBRATED",
                            "file": cal_summary},
            "result": result}


def _refused(name, e):
    return {"schema": SCHEMA, "analysis": name, "status": "REFUSED", "reason": e.reason,
            "detail": e.detail, "offline": True, "frx_sent": False,
            "transmitter_permission": False, "result": None}


def _load_terms(path):
    if not path:
        return None, None
    d, digest = _load_json(path)
    t = calibration.Terms(d)
    return t, t.summary(sha256=digest, source=path)


def _gammas(sweep, terms, z0):
    """(gammas, z0 in force). Calibrated Gammas are referenced to the calibration's Z0."""
    if terms is None:
        return [impedance.gamma_from_z(z, z0) for z in sweep.z], z0
    return calibration.apply(terms, sweep), terms.reference_ohm


def _channel_list(args):
    if args.channels:
        return channels.parse_channel_text(read_bounded(args.channels).decode("utf-8", "replace"))
    parts = [s.strip() for s in args.freq_hz.split(",") if s.strip()]
    if not all(p.isdigit() for p in parts):
        raise AnalysisError("BAD_INPUT", "--freq-hz takes comma-separated integer Hz")
    return channels.check_channels([int(p) for p in parts])


def _run(args):
    """Returns (output dict, is_raw_document)."""
    k = args.analysis
    if k == "metrics":
        s = load_sweep(args.input)
        terms, cs = _load_terms(args.cal)
        g, z0 = _gammas(s, terms, args.reference_ohm)
        kw = {"gammas": g} if terms else {"zs": list(s.z)}     # raw: keep R, X exact
        try:
            res = impedance.analyze(list(s.freqs_hz), z0, swr_threshold=args.swr_threshold,
                                    **kw)
        except ValueError as e:
            raise AnalysisError("BAD_RANGE", str(e))
        return _envelope(k, res, [provenance_summary(s)], cs, s.simulated), False
    if k == "cal-build":
        o, sh, ld = load_sweep(args.open), load_sweep(args.short), load_sweep(args.load)
        return calibration.build(o, sh, ld, plane=args.plane, load_ohm=args.load_ohm,
                                 reference_ohm=args.reference_ohm, created_utc=_now()), True
    if k == "channels-plan":
        res = channels.plan(_channel_list(args), args.span_hz, args.points, args.reference_ohm)
        return _envelope(k, res, []), False
    if k == "channels-eval":
        chans = _channel_list(args)
        terms, cs = _load_terms(args.cal)
        measured, inputs, z0s = [], [], set()
        for path in args.input:
            s = load_sweep(path)
            g, z0 = _gammas(s, terms, args.reference_ohm)
            z0s.add(z0)
            prov = provenance_summary(s)
            measured.append((prov, list(s.freqs_hz), g))
            inputs.append(prov)
        res = channels.evaluate(chans, measured, z0s.pop(), args.swr_limit)
        return _envelope(k, res, inputs, cs, any(i["simulated"] for i in inputs)), False
    if k == "baseline-save":
        return bl.make(load_sweep(args.input), label=args.label, created_utc=_now()), True
    if k == "baseline-compare":
        bd, digest = _load_json(args.baseline)
        base = bl.load(bd)
        new = load_sweep(args.input)
        terms, cs = _load_terms(args.cal)
        gb, z0 = _gammas(base, terms, args.reference_ohm)
        gn, _ = _gammas(new, terms, args.reference_ohm)
        res = bl.compare(base, gb, new, gn, z0, tol_gamma=args.tol_gamma, tol_r=args.tol_r,
                         tol_x=args.tol_x, tol_swr=args.tol_swr)
        binfo = {"source": args.baseline, "sha256": digest, "label": bd.get("label"),
                 "created_utc": bd.get("created_utc")}
        return _envelope(k, res, [binfo, provenance_summary(new)], cs, new.simulated), False
    if k == "cable":
        s = load_sweep(args.input)
        terms, cs = _load_terms(args.cal)
        g, z0 = _gammas(s, terms, args.reference_ohm)
        pts = [impedance.point(f, z0, gamma=x) for f, x in zip(s.freqs_hz, g)]
        length = cable.resonance_length(list(s.freqs_hz), [p["x_ohm"] for p in pts], args.end,
                                        length_m=args.length_m, vf=args.vf,
                                        rs=[p["r_ohm"] for p in pts])
        known = args.length_m if args.length_m is not None else length.get("length_m")
        loss = cable.loss_from_return_loss(list(s.freqs_hz), g, length_m=known, z0=z0,
                                           line_ohm=args.line_ohm)
        return _envelope(k, {"length": length, "loss": loss}, [provenance_summary(s)], cs,
                         s.simulated), False
    if k == "z0":
        terms, cs = _load_terms(args.cal)
        if args.open and args.short and not args.terminated:
            o, sh = load_sweep(args.open), load_sweep(args.short)
            zs = []
            for s in (o, sh):
                g, z0 = _gammas(s, terms, args.reference_ohm)
                z = [impedance.z_from_gamma(x, z0) for x in g]
                if any(v is None for v in z):
                    raise AnalysisError("BAD_INPUT", "a calibrated point is an ideal open "
                                                     "(infinite Z)")
                zs.append(z)
            res = cable.z0_open_short(list(o.freqs_hz), zs[0], list(sh.freqs_hz), zs[1])
            return _envelope(k, res, [provenance_summary(o), provenance_summary(sh)], cs,
                             o.simulated or sh.simulated), False
        if args.terminated and args.termination_ohm is not None and not (args.open or args.short):
            s = load_sweep(args.terminated)
            g, z0 = _gammas(s, terms, args.reference_ohm)
            pts = [impedance.point(f, z0, gamma=x) for f, x in zip(s.freqs_hz, g)]
            if any(p["r_ohm"] is None for p in pts):
                raise AnalysisError("BAD_INPUT", "a calibrated point has infinite Z")
            res = cable.z0_r_extremes(list(s.freqs_hz), [p["r_ohm"] for p in pts],
                                      [p["x_ohm"] for p in pts], args.termination_ohm)
            return _envelope(k, res, [provenance_summary(s)], cs, s.simulated), False
        raise AnalysisError("BAD_INPUT", "give --open and --short, or --terminated with "
                                         "--termination-ohm")
    if k == "tdr":
        s = load_sweep(args.input)
        terms, cs = _load_terms(args.cal)
        g, z0 = _gammas(s, terms, args.reference_ohm)
        res = tdr.tdr(list(s.freqs_hz), g, z0, vf=args.vf, window_name=args.window,
                      mode=args.mode, include_trace=not args.no_trace)
        return _envelope(k, res, [provenance_summary(s)], cs, s.simulated), False
    if k == "tdr-plan":
        return _envelope(k, tdr.harmonic_plan(args.points), []), False
    if k == "synth":
        params = {}
        if args.kind == "rlc":
            params = {"r_ohm": args.r_ohm, "l_henry": args.l_h, "c_farad": args.c_f}
        elif args.kind == "line":
            term = args.termination
            if term not in ("open", "short"):
                try:
                    term = float(term)
                except ValueError:
                    raise AnalysisError("BAD_INPUT", "termination is open, short or ohm")
            params = {"z0_line": args.line_ohm, "length_m": args.length_m, "vf": args.vf,
                      "loss_db_per_m": args.loss_db_per_m, "termination": term}
        return synth.synth_sweep(args.kind, args.center_hz, args.span_hz, args.points,
                                 **params), True
    raise AnalysisError("BAD_INPUT", f"unknown analysis {k!r}")


def run(args, stdout):
    try:
        out, _raw = _run(args)
        code = EXIT_OK
    except AnalysisError as e:
        out, code = _refused(args.analysis, e), EXIT_REFUSED
    stdout.write(dumps(out) + "\n")
    return code
