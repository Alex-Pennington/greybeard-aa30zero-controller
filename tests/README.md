# Tests

All tests are offline. They use MockTransport, FakeClock, MockSafety, injected pre-open checks,
and a fake serial object for the bench tools. No test opens a serial port, enumerates devices,
touches the network, or talks to the analyzer, the Uno or a station. Temporary files go under
`<repo>/.tmp`, never the system temp directory (`tests/support.py:4`).

## Running

From the repo root, with Python 3.11 or later and no extra packages (pyserial is not needed):

```sh
python3 -m unittest discover -s tests -v
```

The expected summary is `Ran 287 tests` / `OK`, exit 0. To run one file, keep `discover`, because the tests import
`tests/support.py` as a top-level module:

```sh
python3 -m unittest discover -s tests -p test_t08_profiles_n_n1.py -v
```

Some suites print bench-tool lines such as `gate one_device: ok (fake)` or `refusing: ...` to
stdout. These come from the fake-serial tests of the bench tools and are expected.

## What each suite covers

Requirement IDs (AA-nn) are in [SPECIFICATION](../docs/SPECIFICATION.md). The test plan and
results are in [VERIFICATION](../docs/VERIFICATION.md).

| ID | File | Tests | Covers | Req AA- |
|---|---|---|---|---|
| T01 | test_t01_boot_unknown_profile.py | 7 | boot, reboot, disconnect and an unknown profile deny measurement permission | 01–03 |
| T02 | test_t02_identify_no_frx.py | 4 | identification never sends `frx` or starts a sweep | 02, 04 |
| T03 | test_t03_request_bounds.py | 5 | centre/span bounds, overflow, negative and odd spans | 05, 06 |
| T04 | test_t04_interlock_denies.py | 7 | invalid or absent route, inhibit or RF observation denies a sweep | 07, 08 |
| T05 | test_t05_ack_gating.py | 7 | missing, wrong or out-of-order `fq`/`sw` acks; `frx` not sent | 09 |
| T06 | test_t06_framing.py | 8 | chunked CRLF records, split bytes, bounded line buffer | 06, 10 |
| T07 | test_t07_record_parse.py | 3 | malformed or extra fields, NaN/inf, negative R, out-of-range X or frequency | 10 |
| T08 | test_t08_profiles_n_n1.py | 6 | N and N+1 profiles with the correct endpoints | 11, 12 |
| T09 | test_t09_count_sequence.py | 11 | unknown profile; extra, missing, duplicate or out-of-order points | 11, 12 |
| T10 | test_t10_partial.py | 5 | timeout, cancel and disconnect keep only a partial, quarantined set | 13, 14 |
| T11 | test_t11_late_records.py | 5 | late records from an old session are rejected; no automatic retry | 09, 12, 19 |
| T12 | test_t12_match.py | 2 | 50 ohm against 50 ohm: SWR 1, return loss INFINITE and explicit | 15 |
| T13 | test_t13_analytic.py | 4 | 100 ohm against 50 ohm gives SWR 2; reactive loads against analytic values | 15 |
| T14 | test_t14_edge_invalid.py | 7 | zero resistance, the open limit, invalid Z and reference; no clipping | 15 |
| T15 | test_t15_calibration_reference.py | 4 | calibrated and uncalibrated metadata; other reference impedances | 16, 17 |
| T16 | test_t16_export_roundtrip.py | 5 | CSV/JSON round trip with partial, invalid and simulated flags | 13, 17 |
| T17 | test_t17_fault_during_sweep.py | 5 | a fault mid-sweep removes permission, keeps the inhibit, and assumes no RF-off | 08, 14, 20 |
| T18 | test_t18_protocol.py | 8 | JSON-lines: malformed, oversize, replay, heartbeat, session loss | 06, 09, 19 |
| T19 | test_t19_seeded_sequences.py | 3 | 10 fixed seeds × 3 profiles × 200 random events; invariants after every event; same seed gives the same history | 01–14, 19 |
| T20 | test_t20_no_permission_no_companions.py | 4 | static checks: no transmitter permission, no companion-repo or network imports, pyserial imported only in `serial_adapter` | 18, 20–22 |
| A01 | test_serial_adapter.py | 15 | serial adapter against a mock: token validation and consumption, pre-open checks, one sweep, no write after `frx` | — |
| A02 | test_kiosk_cli.py | 11 | kiosk `sweep` and `jsonl` CLI; real mode only with an injected mock transport, otherwise it refuses before any open | — |
| A03 | test_b03_replay.py | 3 | replay of the B03 records (BENCH_RECORD BR-2026-12-07-03); SWR 1.179175 against 50 ohm for 58.825234−j1.480794 | — |
| A04 | test_standing_approval.py | 16 | Ruling A standing file (exact match, not consumed), sweep lock (`BUSY`, held for the run, released after a failure), `approval_basis` on every output, post-sweep `off` (once, only after COMPLETE, reply verbatim, never `rf_off_verified`) | — |
| A05 | test_b04_off_tool.py | 11 | `bench_b04_off.py` against a fake serial: `off` once after the trailing `OK`, nothing after a missing `OK`, reply verbatim, gates, single-use token | — |
| A06 | test_command_allowlist.py | 11 | write-boundary allow-list: only `ver`, `off`, `fq`/`sw`/`frx` plus digits, CRLF, ASCII, at most 16 bytes; `BOOTLOADER`, `FLASH*`, `on`, upper case, embedded CR/LF and non-ASCII refused before any byte goes out, on MockTransport and on PySerialTransport with a stand-in port object; the bench scripts' fixed bytes pass | 02 |
| A07 | test_ready_requires_safety.py | 7 | READY only with a valid safety observation; unsafe identify stops in CONFIGURE and `measure` refuses with the safety reason; no automatic promotion; a safety loss while READY latches FAULT; `jsonl --scenario unsafe` | 07, 08, 19 |
| A08 | test_sweep_lock_all_runs.py | 7 | per-run-token runs take the sweep lock: `BUSY` before checks, consumption or open, token kept; lock held for the whole run and released after a refusal; token and standing runs share one lock | — |
| A09 | test_standing_ruling_c.py | 16 | Ruling C standing form (verbatim option text, `widens`, attestation) beside the unchanged Ruling A form; malformed or mixed forms refused before open; `--fixture`: each of the six under Ruling C, only `dummy-load` under Ruling A and a token (refused before the lock, token kept), default `dummy-load`, recorded in `approval_basis` and `metadata` as unverified | — |
| AN01 | test_an01_sol_calibration.py | 20 | U04 SOL: injected error terms recovered exactly and through 6-decimal records; known-R load; singular systems, grid mismatch and uncovered or off-by-1-Hz DUT refused; \|Gamma\| > 1 not clamped | — |
| AN02 | test_an02_metrics.py | 16 | U01/U03 against analytic loads; series RLC resonance and SWR-2 edges; loader refuses incomplete, tampered, NaN and unordered input; B03 replay JSON and CSV agree | 15 |
| AN03 | test_an03_channels.py | 9 | U02 plan lands a record on each channel, prints no approval flag; exact-Hz evaluation | — |
| AN04 | test_an04_baseline.py | 6 | U05 baseline round trip, analytic deltas, required tolerance, mismatch refused | — |
| AN05 | test_an05_cable.py | 13 | U06 length and VF, U08 loss, U09 Z0 (open/short and resistor) on synthetic lossy lines | — |
| AN06 | test_an06_tdr.py | 10 | FFT against a naive DFT; TDR fault distance, resolution and range, bandpass and lowpass | — |
| AN07 | test_an07_analyze_cli.py | 6 | `analyze` CLI chain; analysis modules import no sweep path and write no file | 18 |

The per-file counts above come from counting `def test_` in each file; together they make the 287.

## Mutation checks

These were run by the workers who wrote the suites. They were not rerun for this file.

- **M1 suite** (VERIFICATION.md, "M1 host results"). Four injected defects, each caught by at least
  one failing test:
  - the silent window ignoring bytes;
  - a missing ack being allowed to proceed;
  - `measure` ignoring safety observations;
  - the bench profile completing without `OK`.
- **Standing approval and `off`** (VERIFICATION.md, "Standing approval and post-sweep `off`").
  Two injected defects:
  - `post_sweep_off` sending regardless of sweep status (1 failure);
  - the sweep lock taken shared instead of exclusive (2 failures).
- **Write-boundary allow-list** (not yet recorded in VERIFICATION.md). 20 mutants of `allowlist.py` and of
  the two transport write paths, run against `test_command_allowlist.py`. 18 were caught. The two
  that survived are equivalent: `\d` in place of `[0-9]` (a bytes pattern matches ASCII digits
  only), and `>=` in place of `>` on the 16-byte bound (the pattern already caps a command at
  14 bytes).

- **SOL calibration** (VERIFICATION.md, "Offline analyses"). Nine injected defects in
  `calibration.py`, all caught by AN01/AN07. The determinant guard survived at first and was
  caught after a truly singular case was added.

## Not covered

- No test exercises `PySerialTransport` against a port. Its only run against hardware is the
  bench session BR-2026-12-07-05, which is a record, not a test.
- `bench_b02_ver.py` and `bench_b03_sweep.py` have no test file in this directory.
- The analyses are tested on synthetic models and the B03 replay only, never on a real
  calibration, cable or antenna sweep.
- No test can show that the analyzer is on a dummy load, or that RF stops. Those are bench facts
  (AGENTS.md:6).
