# Host software

`host/greybeard_aa30zero` is the host tool. It needs Python 3.11+ and uses the standard library
only, with one exception: `serial_adapter.py` imports pyserial, and only inside
`PySerialTransport.open()` (DECISIONS "Host tool and serial adapter"). The tests check that rule
(T20, `tests/test_serial_adapter.py`).

- **Status.** 271 offline tests pass ([VERIFICATION](../docs/VERIFICATION.md)). The real serial
  path has run against the device once: a kiosk `sweep` under the standing approval, 60 kHz to
  30 MHz, `frx50`, COMPLETE with 51 records, then `off` acknowledged (BENCH_RECORD
  BR-2026-12-07-05). The per-run token path has not run against the device.
- **Run from:** `host/`, as `python3 -m greybeard_aa30zero <command>`, or from anywhere with
  `PYTHONPATH=<repo>/host`. The standing-approval file and the sweep lock are found relative to
  the package, not to the working directory (`serial_adapter.py:67-69`).

| Module | Role |
|---|---|
| clock, transport | FakeClock, MonotonicClock, MockTransport (scripted bytes at fake times) |
| allowlist | the write-boundary command allow-list every transport write passes first |
| analyzer | synthetic AA-30.ZERO, loads, B03 replay fixture |
| decoder, records | strict CRLF ASCII lines; strict `MHz,R,X` record parse |
| profiles | `sim-n`, `sim-n-plus-1`, `aa30zero-fw150-bench`, `unknown` |
| request | center/span/N validation (AA-05) |
| transaction | one native transaction: silent window, `ver`, `fq`, `sw`, `frx`; no retry |
| supervisor, safety | state machine and mock independent observations (JSON-lines path only) |
| metrics, export | Z, Gamma, SWR, return loss; CSV and metadata JSON |
| jsonl | PROTOCOL.md JSON-lines server, simulation only |
| serial_adapter | the real one-sweep adapter: approvals, sweep lock, pre-open checks, pyserial, post-sweep `off` |
| kiosk, cli | kiosk `sweep` command, `jsonl` command |
| sweepdata, impedance, calibration, channels, baseline, cable, tdr, synth, analysis_cli | offline `analyze`: loader, metrics, SOL calibration, U02 planning, baselines, cable, TDR, synthetic fixtures |

## `sweep`: one kiosk sweep, JSON out

```
python3 -m greybeard_aa30zero sweep --center-hz HZ --span-hz HZ --points N
        [--reference-ohm OHM] [--csv] [--off-after-sweep]
        (--simulate [--profile ID] [--load 50|25|100|reactive|b03-replay]
         | --port PORT (--approval TOKEN.json | --standing) [--fixture F])
```

| Option | Meaning |
|---|---|
| `--center-hz HZ` | sweep centre, integer Hz; sent as `fq<HZ>` |
| `--span-hz HZ` | total span, integer Hz, positive and even; sent as `sw<HZ>` |
| `--points N` | the N in `frx<N>`. The bench profile returns N+1 records followed by `OK` |
| `--reference-ohm OHM` | reference for the SWR, Gamma and return-loss math; default 50. A value other than 25, 50, 75 or 100 is flagged `REFERENCE_NOT_DOCUMENTED` |
| `--simulate` | run against the mock analyzer: no port, no RF, no approval |
| `--profile ID` | simulation profile; default `aa30zero-fw150-bench`. A real run refuses any profile but that one |
| `--load L` | simulated load: `50`, `25`, `100` ohm resistive, `reactive` (50+j50), or `b03-replay` (the B03 records, B03 stimulus only) |
| `--port PORT` | real run: an explicit `/dev/ttyACMn` or `/dev/serial/by-id/...` path. There is no enumeration |
| `--approval TOKEN.json` | real run with a per-run token, which is consumed |
| `--standing` | real run under the standing approval (`config/local-standing-approval.json`); takes the sweep lock |
| `--fixture F` | real run: what is on the analyzer port, one of `dummy-load` (default), `open`, `short`, `load`, `coax-open`, `coax-terminated`. Ruling A and a per-run token accept only `dummy-load`; Ruling C accepts all six. A label and attestation only: software cannot verify it |
| `--off-after-sweep` | send `off` once after a COMPLETE sweep. Off by default |
| `--csv` | add the CSV export to the JSON as `csv` |

Request limits: both endpoints, centre ± span/2, must lie within 60,000–30,000,000 Hz (AA-05).
At most 1001 records (`profiles.py:28`, a tool limit, not a device limit). An odd span, a zero
span or an unknown profile is refused.

Every command shown here was run in `--simulate` mode, or with `--help`, when this file was
written. The real-run lines are the BR-2026-12-07-05 command and the refusal paths.

### Real run (ACTIVE RF)

A run without `--simulate` uses the `aa30zero-fw150-bench` profile at 38400 8N1. It stops before
opening the port unless all of these pass, in order:

1. **The port path** matches `/dev/ttyACMn` or `/dev/serial/by-id/...` (`serial_adapter.py:57`).
2. **The approval** is present and valid:
   - **Per-run token.** A JSON file that must match the request exactly:
     ```json
     {"gate": "KIOSK_SWEEP", "approver": "<name>", "date": "YYYY-MM-DD",
      "stimulus": {"center_hz": 14500000, "span_hz": 1000000, "points_arg": 2},
      "attestations": {"isolated_dummy_load": true, "no_transmitter_path": true,
                       "operator_at_bench_can_unplug": true}}
     ```
     An optional `note` field is allowed. Any other field, a missing field, or a mismatch refuses
     the run. If `TOKEN.json.used` exists, the run is refused.
   - **Standing approval (Alex's Ruling A or Ruling C).** `config/local-standing-approval.json`
     must equal one of two forms field for field: `config/standing-approval.example.json` (Ruling
     A, dummy load) or `config/standing-approval-c.example.json` (Ruling C, bench standards and
     bench coax; it widens Ruling A). An optional `note` is allowed. The file is read as UTF-8,
     is gitignored, and only the coordinator creates it (DECISIONS "Rulings A and B", "Ruling
     C"). It is not consumed.
   - **The fixture** (`--fixture`, default `dummy-load`) must be one the approval covers: Ruling
     C covers all six, Ruling A and a per-run token only `dummy-load`. Otherwise the run is
     refused with `APPROVAL_REQUIRED` before the lock is taken, and a token is not consumed. The
     fixture is the operator's label; software cannot verify it.
3. **The sweep lock** (both paths): the run takes a non-blocking exclusive `flock` on
   `config/local-sweep.lock` from before the pre-open checks to after the close. If the lock is
   held, the run is refused with `BUSY`, nothing is sent and a token is not consumed. Nothing
   waits or retries (`serial_adapter.py:465-487`, `:489-516`).
4. **Pre-open checks** (read-only, `serial_adapter.py:304`): the device's USB ID is `2341:0043`,
   and `fuser PORT` reports no holder.
5. **Token consumption** (token path only): the token is renamed to `TOKEN.json.used`. From here
   a failure is final for that token.

Every byte written after the open also passes the command allow-list (`allowlist.py:18-35`):
only `ver`, `off`, `fq<digits>`, `sw<digits>` and `frx<digits>`, each CRLF-terminated. Anything
else raises `CommandRefused` before it reaches the port.

`--simulate` together with `--port`, `--approval`, `--standing` or `--fixture` is a usage error. So is giving
both `--approval` and `--standing`, or giving neither `--simulate` nor `--port`.

**Sequence.** The port opens once (pyserial, `exclusive=True`, no flow control). Then:

1. A 3 s silent window. Any byte received fails the run before anything is written.
2. `ver`, which must return exactly `AA-30 ZERO 150`.
3. `fq<center>`, then `sw<span>`, each needing `OK` within 2 s.
4. `frx<N>`, once. Nothing is written after it, except the optional `off`.
5. Records are read with a 5 s inter-record deadline and a 20 s hard deadline from `frx`. Each
   goes through the strict parse, the count and frequency check, and the trailing `OK` check.
   Then 3 s of quiet.
6. With `--off-after-sweep`, and only if the sweep is COMPLETE: `off` once, then a read until 5 s
   of quiet (20 s at most). The reply is recorded verbatim.
7. Close.

These timings are tool limits, not device facts (`profiles.py:1-6`). A whole run takes, at most,
about 3 + 3 × 2 + 20 + 3 + 20 s of reads plus the pre-open checks. That bound is arithmetic from
those limits. BR-2026-12-07-05 took 15 s from open to close.

### Exit codes

| Code | Status | Meaning |
|---|---|---|
| 0 | `COMPLETE` | validated record set; a failed `off` does not change this (see `post_sweep_off`) |
| 1 | `REFUSED`, `NOT_RUN` | no `frx` sent. REFUSED: stopped before the open. NOT_RUN: the port opened, but the run failed before `frx` |
| 2 | — | usage error; a message on stderr and nothing on stdout |
| 4 | `PARTIAL`, `INVALID` | `frx` sent; the data is quarantined. PARTIAL: timeout or link loss. INVALID: bad, extra or mismatched data |

### Output (schema `greybeard-aa30zero/kiosk-sweep/1`)

One JSON object on stdout, with sorted keys and no NaN or Infinity (`export.py:114-116`).

| Field | Contents |
|---|---|
| `schema` | `greybeard-aa30zero/kiosk-sweep/1` |
| `ok` | true only for COMPLETE |
| `status`, `reason`, `detail` | status as in the exit-code table. Reasons include `OK`, `APPROVAL_REQUIRED`, `PRE_OPEN_CHECK`, `BUSY`, `BAD_RANGE`, `UNKNOWN_PROFILE`, `BAD_STATE`, `TIMEOUT`, `SESSION_LOST`, `ACK_MISMATCH`, `REPLAY`, `BAD_FRAME`, `BAD_RECORD`, `COUNT_MISMATCH` |
| `simulated` | true for `--simulate` |
| `frx_sent` | whether `frx` may have reached the wire |
| `rf_state` | always `"UNKNOWN"` |
| `notice` | after `frx`: "RF state UNKNOWN after frx: ... Remove the analyzer's power (unplug the Uno USB) to stop RF." Otherwise a notice that `frx` was not sent and RF state is still UNKNOWN while the analyzer is powered |
| `approval_basis` | on every output, refusals included. `kind` (`simulation`, `per-run-token` or `standing`) and `accepted`. An accepted token adds `gate`, `approver`, `date`, `attestations`, `consumed_to`, `lock`, `ruling` (`null`) and `fixture`. An accepted standing approval adds `ruling` (`Ruling A` or `Ruling C`), `ruling_option`, `ruling_date`, `approver`, `relayed_by`, `attestation`, `file`, `lock` and `fixture`, and `widens` under Ruling C. `fixture` is `{name, defaulted, verified_by_software: false, notice}`: the operator's label, not a measurement |
| `post_sweep_off` | `null` without `--off-after-sweep`. Otherwise `requested`, `sent` (true, false or `"UNKNOWN"`), `reply` (verbatim lines), `reply_hex`, `verdict` (`OK`, `SILENCE`, `OTHER` or `SESSION_LOST`), `end` (`quiet`, `max`, `overflow` or a session-lost message), `not_sent_reason`, `evidence`, and `rf_off_verified`, which is always false |
| `request` | `center_hz`, `span_hz`, `points_arg`, `reference_ohm`, `start_hz`, `end_hz` |
| `profile` | the profile in full, including `hardware_verified: false` and its `evidence` |
| `validity` | `simulated`, `completion`, `complete`, `partial`, `quarantined`, `calibration` (`UNCALIBRATED` unless a calibration record is supplied), `calibrated`, `profile_hardware_verified`, `count_expected`, `count_received`, `reference_ohm`, and `transmitter_permission`, which is always false |
| `records[]` | `record`: `raw_line`, `raw_frequency_mhz`, `frequency_hz`, `resistance_ohm` and `reactance_ohm` (the device's strings). `metrics`: `z_mag_ohm`, `phase_deg`, `gamma_re`, `gamma_im`, `gamma_mag`, `swr` with `swr_status`, `return_loss_db` with `return_loss_status`, `flags`, `validity` (`VALID`, `FLAGGED` or `INVALID`) and `reason` |
| `metadata` | schema `greybeard-aa30zero/sweep-metadata/1`: sweep ID, monotonic and UTC times (UTC on real runs), profile, completion, counts, request, calibration, `rf_state`, `rf_notice`, `transmitter_permission`. A real run adds `fixture` (as in `approval_basis`) and `approval_ruling` (`Ruling A`, `Ruling C`, or `null` for a token) |
| `trace` | every open, tx, rx and close, with `t_s` (seconds from the open) and `hex` |
| `csv` | with `--csv` only: the CSV export, including the `simulated`, `completion` and `calibration` columns |
| `pre_open_checks` | on a REFUSED output only: `[{name, ok, detail}]` |

A REFUSED output has `records: []` and no `validity`, `metadata` or `trace`.

**Metric statuses and flags** (`metrics.py`). A perfect match gives `return_loss_status`
`INFINITE` with a null value. |Gamma| = 1 gives `swr_status` `INFINITE`. |Gamma| > 1 or R < 0 gives
`PASSIVITY_VIOLATION`, and the record is `INVALID`. An SWR above the published 100 gives
`SWR_BEYOND_SPECIFIED_RANGE`. Nothing is clamped.

## Calling it from greybeard-ale-public

This section describes the call. Nothing in greybeard-ale-public is built or changed by this repo.

- **One process per operator click.** Run `python3 -m greybeard_aa30zero sweep ...` as a
  subprocess, with an argument list and no shell. Read exactly one JSON object from stdout. Use
  the exit code for flow, and the JSON for display.
- **Never** sweep at kiosk startup, on a timer, in a loop, or as a retry after a failure. A second
  sweep is a second click (Ruling A: "One sweep per click: no schedule, no loop, no retry").
- **Approval.** On the bench, pass `--standing`, and `--fixture` with what the operator says is on
  the port (default `dummy-load`). Under a Ruling A file only `dummy-load` runs. Do not create, copy or edit the standing file
  from the kiosk; only the coordinator creates it. A `BUSY` refusal means another sweep is
  running. Show it, and do not queue the request.
- **Do not kill a running sweep to enforce a short timeout.** The tool's own deadlines end every
  run, and killing it after `frx` leaves the RF state exactly as unknown as letting it finish.
- **Always show** `notice`, `status`, `validity.calibration` (UNCALIBRATED), `validity.simulated`,
  and `validity.partial` or `quarantined` when they are true. Show `post_sweep_off.verdict` with
  the words "command accepted, RF-off not verified".
- **Display data** from `records[].metrics` (SWR, R, X, |Z|, return loss) only when `status` is
  `COMPLETE`. PARTIAL and INVALID records are quarantined, and are diagnostic at most.
- **A result never grants transmitter permission** and does not certify high-power matching
  (AA-18); `transmitter_permission` is always false.
- **Usage errors** (exit 2) produce no JSON. Treat them as a kiosk defect.

## `analyze`: offline analysis of saved sweeps

`python3 -m greybeard_aa30zero analyze <analysis> ...` reads a saved kiosk JSON result, its CSV or
an `analyze synth` file and prints one JSON object. It opens no port, starts no sweep and writes no
file. Methods, formulas, sources, limits and verified examples are in
[ANALYSIS](../docs/ANALYSIS.md).

| Analysis | What it does |
|---|---|
| `metrics [--cal FILE]` | per-point Gamma, SWR, RL, Z, series/parallel and L/C equivalents, Smith point; minimum SWR, resonances, SWR bandwidth |
| `cal-build` | open/short/load error terms; prints the calibration file. A DUT must match its frequencies exactly or is refused |
| `channels-plan`, `channels-eval` | one narrow sweep request per channel (printed only, no approval flag), and per-channel results |
| `baseline-save`, `baseline-compare` | save a sweep as a baseline; point-by-point deltas against a required tolerance |
| `cable`, `z0` | length or velocity factor from resonances, loss, characteristic impedance |
| `tdr`, `tdr-plan` | distance to fault, "low resolution: ~c*VF/(2*span)" |
| `synth` | labelled synthetic sweeps for tests and examples |

Exit codes: 0 OK; 1 REFUSED (reason in the JSON); 2 usage error.

## `jsonl`: offline JSON-lines protocol

```
python3 -m greybeard_aa30zero jsonl [--profile ID] [--load L] [--scenario safe-bench|unsafe] [--boot-id ID]
```

This serves [PROTOCOL](../docs/PROTOCOL.md) v1 on stdin/stdout against the simulator only. No
option reaches a serial port. Defaults: `--profile sim-n-plus-1`, `--load 50`,
`--scenario safe-bench`, `--boot-id sim-boot-1`. `unsafe` makes every mock safety observation
UNKNOWN. READY needs a valid safety observation, so `configure` then answers `ok:false` with state
`CONFIGURE` and reason `INTERLOCK_OPEN`, and `measure` is denied with `INTERLOCK_OPEN`. A safety
loss while READY latches `FAULT` (DECISIONS "READY requires the safe fixture"). A `configure` or `measure` request runs its
simulated transaction to the end before the response is written.

Example (verified):

```sh
printf '%s\n' \
  '{"v":1,"id":1,"op":"configure","boot_id":"sim-boot-1","center_hz":14500000,"span_hz":1000000,"points_arg":2,"reference_ohm":50}' \
  '{"v":1,"id":2,"op":"measure","boot_id":"sim-boot-1"}' \
  '{"v":1,"id":3,"op":"export","boot_id":"sim-boot-1"}' \
  | python3 -m greybeard_aa30zero jsonl --profile aa30zero-fw150-bench --load b03-replay
```

The responses carry states `READY`, then `COMPLETE`, then the export, all with
`"simulation": true`. The ops are `hello`, `status`, `heartbeat`, `configure`, `measure`,
`cancel`, `acknowledge` and `export`. Exit code 0 at end of input.

## Bench tools

`bench_b02_ver.py`, `bench_b03_sweep.py` and `bench_b04_off.py` are the single-use tools recorded
in BR-2026-12-07-01 to -04. Each takes fixed command bytes, four pre-open gates and (B03, B04-off)
a single-use token, which the records keep under `bench/private/approvals/`. They are records of those gates, not tools
for routine use. Usage:

```
python3 -I host/bench_b02_ver.py   /dev/ttyACMn <log-path-under-bench/private>
python3 -I host/bench_b03_sweep.py /dev/ttyACMn <token-path> <log-path>
python3 -I host/bench_b04_off.py   /dev/ttyACMn <token-path> <log-path>
```
