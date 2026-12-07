# Host software

`host/greybeard_aa30zero` is the M1 reference model. It needs Python 3.11+ and uses the standard library only, with one exception: `serial_adapter.py` imports pyserial, and only inside `PySerialTransport.open()`.
- Status: T01–T20 pass offline (docs/VERIFICATION.md). The real serial path has never run against hardware.
- Tests: `python3 -m unittest discover -s tests -v`, run from the repo root.
- CLI: `cd host && python3 -m greybeard_aa30zero <command>`.

| Module | Role |
|---|---|
| clock, transport | FakeClock, MockTransport (scripted bytes at fake times) |
| analyzer | synthetic AA-30.ZERO, loads, B03 replay fixture |
| decoder, records | strict CRLF ASCII lines; strict `MHz,R,X` record parse |
| profiles | `sim-n`, `sim-n-plus-1`, `aa30zero-fw150-bench`, `unknown` |
| request | center/span/N validation (AA-05) |
| transaction | one native transaction: silent window, ver, fq, sw, frx; no retry |
| supervisor, safety | state machine and mock independent observations |
| metrics, export | Z, Gamma, SWR, return loss; CSV and metadata JSON |
| jsonl | PROTOCOL.md JSON-lines server, simulation only |
| serial_adapter | the real one-sweep adapter (approval token, pyserial) |
| kiosk, cli | kiosk `sweep` command, `jsonl` command |

## Kiosk interface (for greybeard-ale-public)

This section describes the call a kiosk would make. Nothing outside this repo is built or changed. The kiosk runs one process per operator request and reads one JSON object from stdout. It must not loop, schedule, retry or sweep at startup. Each real sweep needs either a new approval token or the standing approval.

```
python3 -m greybeard_aa30zero sweep --center-hz HZ --span-hz HZ --points N
        [--reference-ohm OHM] [--csv] [--off-after-sweep]
        (--simulate [--profile ID] [--load 50|25|100|reactive|b03-replay]
         | --port /dev/ttyACMn (--approval TOKEN.json | --standing))
```

- **`--standing` (Alex's Ruling A, DECISIONS "Rulings A and B").** This uses `config/local-standing-approval.json` in place of a per-run token. The file is gitignored, and only the coordinator creates it; `config/standing-approval.example.json` shows the exact contents. It must name Ruling A, the option text and the attestation "bench, dummy load, no antenna, no transmitter path", and it is not consumed.
  - Each invocation still runs one sweep. The run holds a non-blocking `flock` on `config/local-sweep.lock` from before the pre-open checks to after the close. If another run holds the lock, the run is refused with `BUSY` (exit 1) and nothing is sent. Nothing waits, retries, loops or schedules.
  - `--approval` and `--standing` together are a usage error.
- **`--off-after-sweep` (Ruling B), off by default.** It sends `off` CRLF once, only after the sweep is COMPLETE, meaning its trailing `OK` and the quiet window have passed. It is never sent mid-sweep, and never after a NOT_RUN, PARTIAL or INVALID sweep. The tool reads for 5 s of quiet (20 s max) and records the reply verbatim in `post_sweep_off`.
  - That firmware 150 acks `off` rests on one observation (BENCH_RECORD BR-2026-12-07-04).
  - An `OK` is not RF-off evidence: `rf_off_verified` is always false, and `rf_state` stays `UNKNOWN`.

- **`--points N`.** This is the N in `frx<N>`. The bench profile returns N+1 records followed by `OK`.
- **Request limits.** The span must be positive and even. The endpoints must lie within 60,000–30,000,000 Hz.
- **`--simulate`.** Runs the same sweep code against the mock analyzer, with no port and no RF.
- **Real run (no `--simulate`).** This is ACTIVE RF. It uses the `aa30zero-fw150-bench` profile at 38400 8N1 and the explicit port path only, with no enumeration. The run stops before sending anything unless all of these pass:
  - **The approval token is valid.** It is a JSON file that must match the request exactly:
    ```json
    {"gate": "KIOSK_SWEEP", "approver": "<name>", "date": "YYYY-MM-DD",
     "stimulus": {"center_hz": 14500000, "span_hz": 1000000, "points_arg": 2},
     "attestations": {"isolated_dummy_load": true, "no_transmitter_path": true,
                      "operator_at_bench_can_unplug": true}}
    ```
    An optional `note` field is allowed. Any other field, a missing field or a mismatch refuses the run.
  - **The pre-open checks pass.** The device must be USB `2341:0043`, and `fuser` must report no other holder.
  - **The token is consumed.** After the checks, the token is renamed to `TOKEN.json.used`, so it cannot be used twice.
- **Run sequence.** One open, then a 3 s silent window, then `ver`, which must return exactly `AA-30 ZERO 150`. Then `fq` and `sw`, each needing its `OK` within 2 s. Then `frx` once. Nothing is written after `frx`.
  - Reads use a 5 s inter-record deadline and a 20 s hard deadline, then a 3 s quiet window.
  - Records go through the strict parse, the count and frequency check, and the trailing `OK` check. Then the port closes.

**Exit codes:**
- 0: COMPLETE.
- 1: REFUSED or NOT_RUN (no frx sent).
- 2: usage error.
- 4: PARTIAL or INVALID (frx sent, data quarantined).

**Output** (schema `greybeard-aa30zero/kiosk-sweep/1`). Fields:
- `status`, `reason`, `detail`, `frx_sent`.
- `approval_basis`, on every output, refusals included:
  - `kind`: `simulation`, `per-run-token` or `standing`.
  - `accepted`.
  - For an accepted token: its gate, approver, date, attestations and `consumed_to`.
  - For an accepted standing approval: the ruling, option, date, approver, relayed_by, attestation, file and lock.
- `post_sweep_off`: `null` unless `--off-after-sweep` was given. Otherwise it holds `sent`, `reply` (verbatim lines), `reply_hex`, `verdict` (`OK`, `SILENCE` or `OTHER`), `end`, `not_sent_reason`, `evidence` and `rf_off_verified` (always false).
- `rf_state`: always `"UNKNOWN"`.
- `notice`: "RF state UNKNOWN after frx: ... unplug the Uno USB" whenever frx was sent.
- `request`, `profile`.
- `validity`: `simulated`, `completion`, `partial`, `quarantined`, `calibration` (always `UNCALIBRATED` unless a calibration record is supplied), `profile_hardware_verified` (false), counts, `reference_ohm`, `transmitter_permission` (always false).
- `records`: the raw line, MHz, R and X strings, plus `metrics` with |Z|, phase, Gamma, SWR and return loss, each with a status and flags.
- `metadata`.
- `trace`: tx/rx hex with times.
- `csv`: with `--csv`.

Refusals have `status: "REFUSED"` and no records.

**What the kiosk must show:** the `notice`, and the simulated/partial/uncalibrated flags. A result is diagnostic only. It never grants transmitter permission and does not certify high-power matching (AA-18).

## JSON-lines protocol (offline)

`python3 -m greybeard_aa30zero jsonl [--profile ID] [--load L] [--scenario safe-bench|unsafe]` serves PROTOCOL.md v1 on stdin/stdout against the simulator only. No option reaches a serial port. A `configure` or `measure` request runs its simulated transaction to the end before the response is written.

## Bench tools

`bench_b02_ver.py`, `bench_b03_sweep.py` and `bench_b04_off.py` are the single-use bench tools recorded in BENCH_RECORD. B02 and B03 are unchanged. `bench_b04_off.py` (BR-2026-12-07-04) sends one sweep, then `off` once after the trailing `OK`.
