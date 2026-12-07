"""Shared fixtures for the AN tests (docs/ANALYSIS.md). Synthetic data only:
analytic loads and lines, injected SOL error terms, and the B03 replay records.
No port, no device, no RF."""

import io
import json
import os

import support  # noqa: F401  (puts host/ on sys.path)
from greybeard_aa30zero import cli, synth
from greybeard_aa30zero.sweepdata import parse_sweep_bytes

KIOSK_GRID = (15_030_000, 29_940_000, 50)     # BR-2026-12-07-05: 60 kHz-30 MHz, frx50


def synth_doc(kind, center=KIOSK_GRID[0], span=KIOSK_GRID[1], points=KIOSK_GRID[2], **params):
    return synth.synth_sweep(kind, center, span, points, **params)


def sweep_of(doc, name="fixture"):
    return parse_sweep_bytes(json.dumps(doc).encode("utf-8"), name)


def line(termination, *, z0_line=50.0, length_m=10.0, vf=0.66, loss_db_per_m=0.03,
         center=KIOSK_GRID[0], span=KIOSK_GRID[1], points=200):
    return sweep_of(synth_doc("line", center, span, points, z0_line=z0_line, length_m=length_m,
                              vf=vf, loss_db_per_m=loss_db_per_m, termination=termination))


def write(dirname, name, obj):
    path = os.path.join(dirname, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(obj if isinstance(obj, str) else json.dumps(obj))
    return path


def run_cli(argv):
    out = io.StringIO()
    code = cli.main(argv, stdin=io.StringIO(""), stdout=out)
    return code, json.loads(out.getvalue())
