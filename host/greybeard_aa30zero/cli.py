"""Command line.

  sweep   One kiosk sweep, JSON on stdout. --simulate uses the mock; otherwise
          --port and one of --approval (per-run token) or --standing (Ruling A
          or Ruling C standing approval, config/local-standing-approval.json)
          are required and the run is ACTIVE RF. --fixture (default dummy-load)
          labels what is on the port; Ruling A and a token accept only
          dummy-load. --off-after-sweep (default off) sends `off` once after a
          COMPLETE sweep.
  jsonl   Offline JSON-lines supervision protocol on stdin/stdout. Simulation
          only: there is no option that reaches a serial port.
  analyze Offline analysis of saved sweep files (docs/ANALYSIS.md). No port,
          no sweep, no file written.
"""

import argparse
import sys

from . import analysis_cli
from .analyzer import LOADS, SyntheticAnalyzer, b03_replay_analyzer
from .clock import FakeClock
from .export import dumps
from .jsonl import JsonLineServer
from .kiosk import EXIT_USAGE, exit_code, kiosk_sweep
from .profiles import BENCH_FW150, COMPLETION_COUNT_THEN_OK, PROFILES, get_profile
from .serial_adapter import FIXTURES
from .safety import MockSafety, Observation, safe_bench
from .supervisor import Supervisor
from .transport import MockTransport


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        sys.stderr.write(f"{self.prog}: error: {message}\n")
        raise SystemExit(EXIT_USAGE)


def _parser():
    p = _Parser(prog="greybeard_aa30zero")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sweep", help="one kiosk sweep, JSON out")
    s.add_argument("--center-hz", type=int, required=True)
    s.add_argument("--span-hz", type=int, required=True)
    s.add_argument("--points", type=int, required=True, help="the N in frx<N>")
    s.add_argument("--reference-ohm", type=float, default=50.0)
    s.add_argument("--simulate", action="store_true")
    s.add_argument("--profile", choices=sorted(PROFILES), default=None)
    s.add_argument("--load", choices=sorted(LOADS), default="50")
    s.add_argument("--port", help="explicit /dev/ttyACMn or /dev/serial/by-id path (real run)")
    s.add_argument("--approval", help="per-run approval token file (real run)")
    s.add_argument("--standing", action="store_true",
                   help="use the standing approval config/local-standing-approval.json "
                        "(real run; takes the sweep lock)")
    s.add_argument("--fixture", choices=FIXTURES, default=None,
                   help="what is on the analyzer port (real run; default dummy-load). "
                        "Ruling A and a per-run token accept only dummy-load; Ruling C "
                        "accepts all. A label only: software cannot verify it")
    s.add_argument("--off-after-sweep", action="store_true",
                   help="send `off` once after a COMPLETE sweep (BR-2026-12-07-04); "
                        "an OK is not RF-off evidence")
    s.add_argument("--csv", action="store_true", help="include CSV text in the JSON")
    j = sub.add_parser("jsonl", help="offline JSON-lines protocol (simulation only)")
    j.add_argument("--profile", choices=sorted(PROFILES), default="sim-n-plus-1")
    j.add_argument("--load", choices=sorted(LOADS), default="50")
    j.add_argument("--scenario", choices=["safe-bench", "unsafe"], default="safe-bench")
    j.add_argument("--boot-id", default="sim-boot-1")
    analysis_cli.add_parser(sub)
    return p


def build_simulated_supervisor(profile_id, load, scenario, boot_id):
    clock = FakeClock()
    profile = get_profile(profile_id)
    trailing = profile.completion == COMPLETION_COUNT_THEN_OK
    if load == "b03-replay":
        dev = b03_replay_analyzer(ver=profile.expected_ver or "", count_mode=profile.count_mode,
                                  trailing_ok=trailing)
    else:
        dev = SyntheticAnalyzer(ver=profile.expected_ver or "", count_mode=profile.count_mode,
                                trailing_ok=trailing, load=LOADS[load])
    transport = MockTransport(clock, dev)
    safety = safe_bench() if scenario == "safe-bench" else MockSafety(Observation())
    return Supervisor(clock=clock, transport=transport, safety=safety, profile=profile,
                      boot_id=boot_id, simulated=True)


def run_jsonl(args, stdin, stdout):
    sup = build_simulated_supervisor(args.profile, args.load, args.scenario, args.boot_id)
    server = JsonLineServer(sup)
    for raw in stdin.buffer if hasattr(stdin, "buffer") else stdin:
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if not raw.strip():
            continue
        stdout.write(dumps(server.handle(raw.rstrip(b"\r\n"))) + "\n")
        stdout.flush()
    return 0


def main(argv=None, stdin=None, stdout=None):
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    args = _parser().parse_args(argv)
    if args.cmd == "jsonl":
        return run_jsonl(args, stdin, stdout)
    if args.cmd == "analyze":
        return analysis_cli.run(args, stdout)
    if args.simulate and (args.port or args.approval or args.standing or args.fixture):
        sys.stderr.write("--simulate takes no --port, --approval, --standing or --fixture\n")
        return EXIT_USAGE
    if args.approval and args.standing:
        sys.stderr.write("give --approval or --standing, not both\n")
        return EXIT_USAGE
    if not args.simulate and not args.port:
        sys.stderr.write("a real sweep needs --port and --approval or --standing; "
                         "use --simulate otherwise\n")
        return EXIT_USAGE
    out = kiosk_sweep(center_hz=args.center_hz, span_hz=args.span_hz, points_arg=args.points,
                      reference_ohm=args.reference_ohm, simulate=args.simulate,
                      profile_id=args.profile, load=args.load, port=args.port,
                      approval=args.approval, standing=args.standing,
                      off_after_sweep=args.off_after_sweep, fixture=args.fixture,
                      include_csv=args.csv)
    stdout.write(dumps(out) + "\n")
    return exit_code(out)
