# Verification plan

Host-only synthetic acceptance. Use fake clock, independent mock safety inputs and byte transport, not command echoes as feedback. No real RF or ports.

| ID | Test | Req AA- |
|---|---|---|
| T01 | boot/reboot/disconnect, unknown profile: permission denied | 01–03 |
| T02 | identification never generates FRX or auto sweep | 02,04 |
| T03 | center/span bounds, overflow, negative and odd spans | 05,06 |
| T04 | invalid or absent route/inhibit/RF evidence denies sweep | 07,08 |
| T05 | FQ/SW ACK missing/wrong/out of order; FRX not sent | 09 |
| T06 | chunked CRLF records, split bytes, bounded buffer | 06,10 |
| T07 | malformed/extra fields, NaN/inf, negative R, excessive X/frequency | 10 |
| T08 | N and N+1 fixture profiles, correct endpoints | 11,12 |
| T09 | unknown profile, extra/missing/duplicate/out-of-order points | 11,12 |
| T10 | timeout/cancel/disconnect preserves partial set only | 13,14 |
| T11 | late old-session records rejected; no automatic retry | 09,12,19 |
| T12 | 50-ohm perfect match, SWR=1, infinite RL explicit | 15 |
| T13 | 100-ohm resistive vs 50 ohm, SWR=2; reactive analytic reference | 15 |
| T14 | zero resistance/open-limit/invalid Z and reference, no clipping | 15 |
| T15 | calibrated vs uncalibrated metadata and alternate reference | 16,17 |
| T16 | CSV/JSON roundtrip with partial/invalid/simulated flags | 13,17 |
| T17 | fault during sweep removes permission, keeps station inhibited; no assumed RF off | 08,14,20 |
| T18 | protocol malformed/oversize/replay/heartbeat/session loss | 06,09,19 |
| T19 | fixed-seed event sequences; all invariants after each event | 01–14,19 |
| T20 | diagnostic result never grants transmitter permission or changes companions | 18,20–22 |

Physical gates (not authorized by this plan): B01 inventory Uno and analyzer, preserve firmware; B02 isolated power/serial and reset characterization; B03 passive load fixture, no transmitter connected, explicit owner approval for RF measurement; B04 verify count/timeout/completion and independent RF-off evidence; B05 known-load calibration/repeatability and uncertainty; B06 future shared-antenna isolation and independent hardware inhibit qualified with appropriate non-destructive tests; B07 integration and final qualified review. Record actual PASS/FAIL/BLOCKED/NOT RUN. M1 cannot certify physical safety. Never expose analyzer to high power to test protection.

## M1 host results — 2026-12-07, branch feat/m1-host-tool

Command, from the repo root: `python3 -m unittest discover -s tests -v`. Python 3.12.3, standard library only. All tests are offline: MockTransport, FakeClock and MockSafety. No serial port, device enumeration or network access. Verbatim summary: `Ran 139 tests in 1.107s` / `OK`, exit 0. These are simulated results only. They certify no physical behaviour (see the physical gates above).

| ID | Test file (tests/) | Tests | Result |
|---|---|---|---|
| T01 | test_t01_boot_unknown_profile.py | 7 | PASS |
| T02 | test_t02_identify_no_frx.py | 4 | PASS |
| T03 | test_t03_request_bounds.py | 5 | PASS |
| T04 | test_t04_interlock_denies.py | 7 | PASS |
| T05 | test_t05_ack_gating.py | 7 | PASS |
| T06 | test_t06_framing.py | 8 | PASS |
| T07 | test_t07_record_parse.py | 3 | PASS |
| T08 | test_t08_profiles_n_n1.py | 6 | PASS |
| T09 | test_t09_count_sequence.py | 11 | PASS |
| T10 | test_t10_partial.py | 5 | PASS |
| T11 | test_t11_late_records.py | 5 | PASS |
| T12 | test_t12_match.py | 2 | PASS |
| T13 | test_t13_analytic.py | 4 | PASS |
| T14 | test_t14_edge_invalid.py | 7 | PASS |
| T15 | test_t15_calibration_reference.py | 4 | PASS |
| T16 | test_t16_export_roundtrip.py | 5 | PASS |
| T17 | test_t17_fault_during_sweep.py | 5 | PASS |
| T18 | test_t18_protocol.py | 8 | PASS |
| T19 | test_t19_seeded_sequences.py | 3 | PASS |
| T20 | test_t20_no_permission_no_companions.py | 4 | PASS |
| A01 | test_serial_adapter.py: approval token, pre-open checks, one sweep, no write after frx, run against a mock only | 15 | PASS |
| A02 | test_kiosk_cli.py: kiosk `sweep` and `jsonl` CLI | 11 | PASS |
| A03 | test_b03_replay.py: synthetic replay of BENCH_RECORD BR-2026-12-07-03; SWR 1.179175 against 50 ohm for 58.825234−j1.480794 | 3 | PASS |

How each test meets its requirement:
- **T19.** It runs 10 fixed seeds × 3 profiles × 200 weighted random events. The sequences reach every state, including MEASURING, COMPLETE and STOPPING, and send frx 20, 20 and 14 times. Invariants are checked after every event. Two runs with the same seed give identical histories and byte traces.
- **Mutation check.** Four injected defects were each caught by at least one failing test:
  - the silent window ignoring bytes;
  - a missing ACK being allowed to proceed;
  - `measure` ignoring safety observations;
  - the bench profile completing without `OK`.
- **Serial adapter.** It was tested only against MockTransport. `PySerialTransport.open()` has never run, so its behaviour on hardware is NOT DETERMINABLE from this suite.
- **Not covered.** Resonance and bandwidth analysis (SPECIFICATION Math) is not implemented and has no test.

## Standing approval and post-sweep `off` — 2026-12-07, branch feat/standing-approval-off

Command, from the repo root: `python3 -m unittest discover -s tests -v`. Python 3.12.3. Verbatim summary: `Ran 166 tests in 1.174s` / `OK`, exit 0. All tests are offline: MockTransport, FakeClock, injected pre-open checks, and a fake serial object for the bench tool.

| ID | Test file (tests/) | Tests | Result |
|---|---|---|---|
| A04 | test_standing_approval.py: Ruling A standing file (exact, not consumed), sweep lock (`BUSY`, held during the run, released after a failure), `approval_basis` on every output, token path unchanged, optional post-sweep `off` (once, only after COMPLETE, reply verbatim, never `rf_off_verified`) | 16 | PASS |
| A05 | test_b04_off_tool.py: `bench_b04_off.py` against a fake serial object (off once after OK, nothing after a missing OK, reply verbatim, gates, single-use token) | 11 | PASS |

- **Mutation check.** Two injected defects were each caught: `post_sweep_off` sending regardless of sweep status (1 failure), and the lock taken shared instead of exclusive (2 failures).
- **Not covered.** The standing path and `--off-after-sweep` have never run against the device through the kiosk command. Only `bench_b04_off.py` has (BR-2026-12-07-04).

## Allow-list, READY rule and sweep lock — 2026-12-07, branch fix/allowlist-ready-lock

Command, from the repo root: `python3 -m unittest discover -s tests -v`. Python 3.12.3. Verbatim summary: `Ran 191 tests in 1.475s` / `OK`, exit 0. All tests are offline: MockTransport, FakeClock, MockSafety, injected pre-open checks, and stand-in serial objects. The suite creates no file under `config/`.

| ID | Test file (tests/) | Tests | Result |
|---|---|---|---|
| A06 | test_command_allowlist.py: the write-boundary allow-list admits only `ver`, `off`, `fq<digits>`, `sw<digits>` and `frx<digits>`, CRLF-terminated, lower-case ASCII, 1 to 9 digits, at most 16 bytes, one command per write. `BOOTLOADER`, `FLASH*`, `on`, upper case, embedded CR or LF, NUL and non-ASCII are refused before any byte goes out, on MockTransport and on PySerialTransport with a stand-in port object. Every command the request builder makes passes, and so do the fixed bytes of `bench_b02_ver.py`, `bench_b03_sweep.py` and `bench_b04_off.py`, read with `ast` | 11 | PASS |
| A07 | test_ready_requires_safety.py: READY only with a valid safety observation. An unsafe identify stops in CONFIGURE and `measure` refuses with the safety reason; nothing promotes CONFIGURE to READY on its own; a safety loss or a stale observation while READY latches FAULT, cleared only by `acknowledge`; `jsonl --scenario unsafe` never reports READY (AA-07, AA-08, AA-19) | 7 | PASS |
| A08 | test_sweep_lock_all_runs.py: per-run-token runs take the sweep lock. A held lock refuses with `BUSY` before the pre-open checks, before token consumption and before any open, and the token stays usable; the lock is held for the whole run and released after a refusal; a bad token is refused before the lock; token and standing runs share one lock through `kiosk_sweep` | 7 | PASS |

- **Mutation check, allow-list.** 20 mutants of `allowlist.py` and of the two transport write paths (`transport.py`, `serial_adapter.py`), each run against `test_command_allowlist.py`. 18 were killed. The 2 survivors are equivalent mutants:
  - `\d` in place of `[0-9]`: a bytes pattern matches ASCII digits only, so the two are the same;
  - `>=` in place of `>` on the 16-byte bound: the pattern already caps a command at 14 bytes, so no input reaches 16.
- **Existing tests changed.** A01, A02 and A04 now pass a lock path under `<repo>/.tmp` on their token runs, because token runs now take the lock.
- **Not covered.** The bench scripts write through pyserial directly and are not routed through the allow-list; only their fixed bytes are checked. `PySerialTransport.write` is checked with a stand-in port object, never against a port. The allow-list, READY rule and lock on token runs have not run against the device.

## Ruling C standing form and `--fixture` — 2026-12-07, branch feat/standing-bench-standards

Command, from the repo root: `python3 -m unittest discover -s tests -v`. Python 3.12.3. Verbatim summary: `Ran 287 tests in 1.991s` / `OK`, exit 0. All tests are offline: MockTransport, FakeClock and injected pre-open checks; the standing file, token and lock live under `<repo>/.tmp`.

| ID | Test file (tests/) | Tests | Result |
|---|---|---|---|
| A09 | test_standing_ruling_c.py: the Ruling C standing form (option label and text verbatim, `widens`, attestation) is accepted beside the unchanged Ruling A form, with `\u03a9` or a literal Ω; malformed, mixed or extra-field files refused before open. `--fixture`: each of the six runs under Ruling C; under Ruling A every fixture but `dummy-load` is refused with `APPROVAL_REQUIRED` before the lock and the open; a per-run token accepts only `dummy-load` and is not consumed by a refusal; an unknown fixture gives `BAD_RANGE`; no `--fixture` defaults to `dummy-load`; the fixture and ruling are recorded in `approval_basis` and `metadata` with `verified_by_software: false`; `--simulate` with `--fixture` is a usage error (DECISIONS "Ruling C") | 16 | PASS |

- **Existing tests unchanged.** A04 and A08 pass as before; a Ruling A file and calls without `--fixture` behave as they did.
- **Not covered.** No sweep under Ruling C, and no sweep into any fixture but the dummy load, has run against the device. The fixture label cannot be checked by software.

## Physical gates B01–B07 — status 2026-12-07

> *Superseded 2026-12-07: "Physical gates (not authorized by this plan)" above still holds for
> this plan. B01 to B04 have since been run, or waived, under Alex's separate rulings
> (DECISIONS.md). The "M1 host results" section names branch feat/m1-host-tool, and that branch is
> now merged to `main`.*

The bench sessions were narrower than some of the gate definitions above. The second column says
where they differ.

| Gate | Result | What was and was not covered | Record |
|---|---|---|---|
| B01 inventory | PASS with deviation | The USB identity was read from sysfs and udev. The firmware was read back in BR-02 and found to be an HX711 program, not a bridge, so "preserve firmware" was overridden by ruling. `ID_MM_DEVICE_IGNORE` is absent, and the coordinator revised the gate. | BR-2026-12-07-01, -02 |
| B02 power/serial/reset | Serial: PASS. Reset and power: NOT RUN | `ver` → `AA-30 ZERO 150` at 38400 8N1, after a first FAIL on the HX711 program. The reset on open is indirect only. The power arrangement is inferred, not isolated or observed. | BR-2026-12-07-01, -02; DECISIONS D02 |
| B03 passive load, first RF | PASS | One `frx2` into the dummy load, which is the owner's report and was not observed. No transmitter is connected, also by owner attestation. | BR-2026-12-07-03 |
| B04 count/timeout/completion; RF-off | Count and completion: observed. RF-off: WAIVED BY OWNER | N+1 followed by `OK` in three sweeps. `off` → `OK` twice (B04-off PASS for "is `off` acknowledged"). No independent RF observer. Timeout behaviour on the device was not exercised. | BR-2026-12-07-03, -04, -05 |
| B05 calibration, repeatability | NOT RUN | No calibration standards. One-off readings vary by about 1.5 ohm between runs, and the cause is NOT DETERMINABLE. | BR-2026-12-07-05 |
| B06 shared-antenna isolation | NOT RUN | Excluded by Ruling A. | DECISIONS "Rulings A and B" |
| B07 integration, final review | NOT RUN | The kiosk call is described in host/README.md and not built in greybeard-ale-public. | host/README.md |

The first real run of the kiosk `sweep` command (standing approval, 60 kHz–30 MHz, `frx50`,
51 records, then `off` → `OK`) is BR-2026-12-07-05. It is the only run of `PySerialTransport`
against the device. The "Serial adapter" and "Not covered" bullets above predate it.

## Offline analyses — 2026-12-07, branch feat/analysis

Command, from the repo root: `python3 -m unittest discover -s tests -v`. Python 3.12.3, standard library only. Verbatim summary: `Ran 246 tests in 1.650s` / `OK`, exit 0. Every AN test uses synthetic models (analytic loads, lossy lines, injected SOL error terms) or the B03 replay through the mock. No serial port, device or network; nothing is swept.

| ID | Test file (tests/) | Tests | Result |
|---|---|---|---|
| AN01 | test_an01_sol_calibration.py: U04 SOL. Recovers 200 random injected error-term sets exactly, and the fixture's terms through 6-decimal records (error < 1e-6); known-R load; raw-reference invariance; singular systems refused; grid mismatch, uncovered or off-by-1-Hz DUT refused (no extrapolation); provenance; malformed calibration files refused; \|Gamma\| > 1 not clamped | 20 | PASS |
| AN02 | test_an02_metrics.py: U01/U03 against 100, 25, 50+j50 and capacitive loads; match, open and beyond-unit-circle; series RLC resonance and analytic SWR-2 edges; sweep-edge bandwidth; loader strictness (non-COMPLETE, quarantined, tampered, NaN, unordered, oversize); B03 replay JSON and CSV agree, SWR 1.179175 | 16 | PASS |
| AN03 | test_an03_channels.py: U02 plan puts a record on each channel (even N only), refuses odd N and non-dividing spans, lists out-of-range channels, prints no approval flag; evaluation by exact Hz, PASS/FAIL/NOT_MEASURED | 9 | PASS |
| AN04 | test_an04_baseline.py: U05 save/load keeps verbatim records; analytic deltas; tolerance required; grid and provenance mismatch refused | 6 | PASS |
| AN05 | test_an05_cable.py: U06 length and VF from open and short lines (10 m, 25 m, 6 m; VF 0.66, 0.82); single crossing and no crossing; U08 loss = RL/2 (0.03 dB/m), with and without `--line-ohm`; U09 Z0 from open/short (50, 75, 93 ohm) and from R extremes (75 ohm) | 13 | PASS |
| AN06 | test_an06_tdr.py: radix-2 FFT against a naive DFT; windows; bandpass fault at 10 m and 37 m; stated resolution 3.3 m and range; lowpass open/short sign, distance and 50/75 ohm impedance profile; harmonic plan; non-uniform and non-harmonic grids refused | 10 | PASS |
| AN07 | test_an07_analyze_cli.py: CLI chain synth -> cal-build -> metrics/channels-eval/tdr --cal; no analysis module imports the sweep path, `os` or `subprocess`, or writes files; outputs offline with no permission; exit codes | 6 | PASS |

- **Mutation check (SOL maths, `calibration.py`).** Nine injected defects, each caught by AN01/AN07: the Ga·Gm matrix term, the e01e10 sign, the correction denominator sign, the forward-model sign, a Cramer column swap, the determinant guard removed, the coverage check removed, the raw reference swapped for the calibration reference, and the load standard ignoring `--load-ohm`. The determinant guard first survived; AN01 then gained a truly singular case (all standards read alike) and it was caught.
- **Not covered.** No analysis has run on a real calibration, cable or antenna sweep. Real accuracy is ND-14. Whether firmware 150 reports an open standard inside the published R/X range is NOT DETERMINABLE.
