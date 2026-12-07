# Greybeard AA-30.ZERO controller

A host tool that runs single, manually triggered impedance sweeps on a RigExpert AA-30.ZERO
antenna analyzer from Ubuntu, for the greybeard-ale-public engineering kiosk.

- **Analyzer:** the original RigExpert AA-30.ZERO (not the ZERO II). It answers `ver` with
  `AA-30 ZERO 150` ([BENCH_RECORD](docs/BENCH_RECORD.md) BR-2026-12-07-02). Inference: 150 is
  firmware 1.5 ([CAPABILITY_SURVEY](docs/CAPABILITY_SURVEY.md) §2, ND-08).
- **Bridge:** an Arduino Uno R3 (USB `2341:0043`, BR-2026-12-07-01) running RigExpert's stock
  `AA-30_ZERO_serial_repeater.ino` [1], flashed and read back on 2026-12-07 (BR-2026-12-07-02,
  [DECISIONS](docs/DECISIONS.md) "D01/D02/D03 update").
- **Link:** USB CDC ACM at 38400 8N1, measured (DECISIONS "D01/D02/D03 update", D02).
- **Host:** Python 3.11+ on Ubuntu, with the standard library only. pyserial is needed for real
  runs only.

The analyzer is a low-level RF source, about +13 dBm (CAPABILITY_SURVEY §2, [2]). Every sweep
transmits on the frequencies it steps through.

## Status

The tool is built and bench-tested on one unit. Measurements are uncalibrated. Use is limited to
a bench with a dummy load; there is no antenna and no transmitter path.

| Gate | Result | Record |
|---|---|---|
| B01, read-only USB inventory | PASS with deviation (ModemManager ignore property absent) | BR-2026-12-07-01 |
| B02, single `ver` | FAIL first: the Uno held an HX711 load-cell program, not a bridge | BR-2026-12-07-01, BR-2026-12-07-02 |
| Bridge flash, stock RigExpert repeater | PASS, verified by readback | BR-2026-12-07-02 |
| B02 rerun after the flash | PASS: `AA-30 ZERO 150` | BR-2026-12-07-02 |
| B03, first sweep (`frx2`) into the dummy load | PASS: 3 records (N+1), then `OK` | BR-2026-12-07-03 |
| B04, independent RF-off evidence | WAIVED BY OWNER (not passed) | BR-2026-12-07-03 |
| B04-off, `off` once after a sweep | PASS: `off` gets `OK`; RF-off not verified | BR-2026-12-07-04 |
| Kiosk `sweep`, first real run (standing approval, 60 kHz–30 MHz, `frx50`) | PASS: 51 records, then `OK`; `off` gets `OK` | BR-2026-12-07-05 |

Offline tests: 287 pass ([VERIFICATION](docs/VERIFICATION.md), [tests](tests/README.md)).
Gates B05 to B07 (calibration, shared antenna, integration) are NOT RUN
([VERIFICATION](docs/VERIFICATION.md), physical gate status).

## Safety model

- **RF state is UNKNOWN once `frx` has been sent, and the tool never claims otherwise.** No
  completion line, timeout, port close or reply to `off` proves that RF stopped (DECISIONS D05).
  Every output carries `"rf_state": "UNKNOWN"`. The bench record goes further: RF state is unknown
  whenever the analyzer is powered (BENCH_RECORD.md:152).
- **Unplugging is the RF-off.** The analyzer takes its 5 V from the Uno, and the Uno takes its
  power from Saga's USB (inference, [RF_PLAN](docs/RF_PLAN.md) §1). Unplugging the Uno's USB cable
  removes that power. In every RF ruling to date, Alex at the bench is the RF-off method
  (BR-2026-12-07-03, -04, -05).
- **`off` is a courtesy, not a stop.** `--off-after-sweep` sends `off` once after a COMPLETE sweep.
  Firmware 150 has answered `OK` twice (BR-2026-12-07-04, -05). That shows the command was
  accepted, not that RF stopped, so `rf_off_verified` is always false.
- **Bench, dummy load or bench standards only.** Alex's Ruling A approves kiosk sweeps "while the
  analyzer sits on the bench into a dummy load" and keeps antenna use out (DECISIONS "Rulings A
  and B"). Ruling C widens it to "an open, a short, a 50 Ω load, or a coax with no far-end
  connection or with a resistor on it", still "never an antenna or transmitter path" (DECISIONS
  "Ruling C"). The operator names the fixture with `--fixture`; under a Ruling A file only
  `dummy-load` runs. No antenna, tuner, radio or transmitter path may be on the SMA. The vendor warns against connecting
  the analyzer to an antenna with active transmitters nearby (CAPABILITY_SURVEY §7.1, [3]).
  Software cannot check this condition or the fixture label (AGENTS.md:6).
- **One sweep per request.** A run sends `frx` once and never writes after it. It never sweeps at
  startup, and never loops, schedules or retries (`host/greybeard_aa30zero/transaction.py:155-163`,
  `serial_adapter.py:1-41`). Every real run, per-run token or standing, takes the same exclusive
  lock, so two runs cannot overlap; a held lock gives `BUSY` and leaves a token unused (DECISIONS
  "Sweep lock on every real run").
- **No `BOOTLOADER`, no `FLASH*` commands.** `BOOTLOADER` switches the analyzer into a 115200-baud
  loader that the 38400 bridge cannot talk to. `FLASHE`, `FLASHW` and `FLASHS` change stored state
  or reset the analyzer (CAPABILITY_SURVEY §3.5, §7.3). The tool cannot send any of them. It has
  no free-text command path, and the only bytes it ever writes are `ver`, then `fq<int>`,
  `sw<int>` and `frx<int>` built from validated integers, and optionally `off`
  (`transaction.py:198-207`, `request.py:51-54`, `serial_adapter.py:126`). As a second layer, every
  write to any transport, mock or real, first passes an allow-list. It accepts only `ver\r\n`,
  `off\r\n`, `fq<digits>\r\n`, `sw<digits>\r\n` and `frx<digits>\r\n` (lower-case ASCII, 1 to 9
  digits, at most 16 bytes, one command per write). Anything else raises before a byte goes out
  (`allowlist.py:18-35`, `transport.py:92`, `serial_adapter.py:375`).
- **Never update the analyzer firmware through the Uno.** The vendor says "Don't use Arduino"
  (CAPABILITY_SURVEY §4.4, [4]). The analyzer stays on its installed firmware
  ([firmware/README](firmware/README.md)).

## Quick start

Install (Ubuntu):

```sh
sudo apt install python3            # 3.11 or later; tested on 3.12.3
sudo apt install python3-serial     # real runs only; the tests and --simulate do not need it
```

A real run also needs read/write access to the port (`/dev/ttyACM0` is `root:dialout 0660`,
BR-2026-12-07-01) and `fuser` (package `psmisc`) for the pre-open check.

Run the tests from the repo root:

```sh
python3 -m unittest discover -s tests -v
```

Run a simulated sweep (mock analyzer, no port, no RF):

```sh
cd host
python3 -m greybeard_aa30zero sweep --simulate \
    --center-hz 14500000 --span-hz 1000000 --points 2 --load b03-replay --off-after-sweep
```

Run a real sweep under the standing approval. **This is ACTIVE RF.** It needs the bench
conditions above, and `config/local-standing-approval.json`, which only the coordinator creates.
This is the command recorded in BR-2026-12-07-05:

```sh
cd host
python3 -m greybeard_aa30zero sweep --port /dev/ttyACM0 --standing \
    --center-hz 15030000 --span-hz 29940000 --points 50 --off-after-sweep
```

Example output, **illustrative**: trimmed from the simulated run above. Long fields are elided as
`…`, and the real output carries more fields ([host/README](host/README.md)).

```json
{
  "schema": "greybeard-aa30zero/kiosk-sweep/1",
  "ok": true, "status": "COMPLETE", "reason": "OK", "simulated": true,
  "frx_sent": true, "rf_state": "UNKNOWN",
  "notice": "RF state UNKNOWN after frx: no stop command is documented and completion, timeout or port close does not prove RF off. Remove the analyzer's power (unplug the Uno USB) to stop RF.",
  "approval_basis": {"kind": "simulation", "accepted": true, "detail": "…"},
  "post_sweep_off": {"sent": true, "reply": ["OK\r\n"], "verdict": "OK", "rf_off_verified": false, "…": "…"},
  "validity": {"completion": "COMPLETE", "calibration": "UNCALIBRATED", "count_expected": 3,
               "count_received": 3, "reference_ohm": 50.0, "transmitter_permission": false, "…": "…"},
  "records": [
    {"record": {"raw_line": "14.000000,58.825234,-1.480794", "frequency_hz": 14000000,
                "resistance_ohm": "58.825234", "reactance_ohm": "-1.480794", "…": "…"},
     "metrics": {"swr": 1.179175068707541, "return_loss_db": 21.700290838972474,
                 "validity": "VALID", "flags": [], "…": "…"}}
  ]
}
```

Exit codes: 0 COMPLETE; 1 REFUSED or NOT_RUN (no `frx` sent); 2 usage error; 4 PARTIAL or
INVALID (`frx` sent, data quarantined).

Analyse a saved sweep offline. This opens no port, sends nothing and writes no file
([ANALYSIS](docs/ANALYSIS.md)):

```sh
cd host
python3 -m greybeard_aa30zero analyze metrics --input result.json
```

`analyze` also builds and applies an open/short/load calibration, plans and checks per-channel
sweeps, compares a sweep with a saved baseline, and estimates cable length, velocity factor, loss,
Z0 and distance to fault.

## Approval model

A real sweep runs only with one of two approvals. A simulated sweep needs neither.

| | Per-run token (`--approval FILE`) | Standing approval (`--standing`) |
|---|---|---|
| Ruling | Alex's approval of that one run (DECISIONS "Host tool and serial adapter") | Alex's Ruling A, "Standing: manual, dummy load" (DECISIONS "Rulings A and B"), or Ruling C, "Extend to bench standards (Recommended)", which widens it (DECISIONS "Ruling C") |
| File | any path; a JSON object with gate `KIOSK_SWEEP`, approver, date, the exact stimulus and three bench attestations ([host/README](host/README.md)) | `config/local-standing-approval.json`, gitignored; contents fixed, in one of two forms: `config/standing-approval.example.json` (Ruling A) or `config/standing-approval-c.example.json` (Ruling C) |
| Fixture (`--fixture`) | `dummy-load` only | Ruling A: `dummy-load` only. Ruling C: `dummy-load`, `open`, `short`, `load`, `coax-open` or `coax-terminated`. Default `dummy-load`; a label, not verified |
| Who creates it | not named in the repo. Inference: the session that carries Alex's approval for the run, as the B03 and B04-off tokens were (BR-2026-12-07-03, -04) | only the coordinator (DECISIONS "Rulings A and B") |
| Use | consumed: renamed to `FILE.used` after the pre-open checks and before the open | not consumed; each run takes the sweep lock |
| Scope | the exact stimulus in the token | any stimulus within the request limits, one sweep per invocation |

Neither file is evidence of the bench state. Each records a ruling and its conditions
(DECISIONS "Rulings A and B", inference paragraph). Every output records which one was used, the
ruling and the fixture label, in `approval_basis`.

## Repository layout

| Path | Contents |
|---|---|
| `host/greybeard_aa30zero/` | the package: transaction, profiles, parser, metrics, export, serial adapter, kiosk `sweep`, JSON-lines simulator, offline `analyze` ([host/README](host/README.md)) |
| `host/bench_b02_ver.py`, `bench_b03_sweep.py`, `bench_b04_off.py` | single-use bench tools, as recorded in BENCH_RECORD |
| `tests/` | offline unittest suite ([tests/README](tests/README.md)) |
| `config/` | `profile.example.json`, `standing-approval.example.json`; `config/local*` is gitignored |
| `firmware/` | notes on the Uno bridge and analyzer firmware; no firmware is stored ([firmware/README](firmware/README.md)) |
| `docs/` | requirements, records, decisions and plans (index below) |
| `bench/private/` | gitignored; raw bench logs, tokens and the Uno flash backup stay here, outside Git |

## Documentation

| Document | What it holds |
|---|---|
| [OPERATOR](docs/OPERATOR.md) | one-page bench operator's guide |
| [host/README](host/README.md) | CLI reference, output schema, exit codes, kiosk call |
| [tests/README](tests/README.md) | how to run the tests and what each suite covers |
| [firmware/README](firmware/README.md) | Uno bridge and analyzer firmware state |
| [BENCH_RECORD](docs/BENCH_RECORD.md) | every bench session, with byte traces (BR-2026-12-07-01 to -05) |
| [DECISIONS](docs/DECISIONS.md) | open decisions D01–D11 and Alex's rulings |
| [ANALYSIS](docs/ANALYSIS.md) | offline `analyze`: SOL calibration, metrics, channels, baselines, cable and TDR, with formulas and sources |
| [CAPABILITY_SURVEY](docs/CAPABILITY_SURVEY.md) | what the AA-30.ZERO can do, with sources and the NOT DETERMINABLE register |
| [RF_PLAN](docs/RF_PLAN.md) | the B03/B04 RF plan and its status |
| [SPECIFICATION](docs/SPECIFICATION.md) | requirements AA-01 to AA-22, the state model and the math |
| [VERIFICATION](docs/VERIFICATION.md) | test matrix T01–T20, results and physical gates B01–B07 |
| [HARDWARE](docs/HARDWARE.md) | published specifications and established bench facts |
| [NATIVE_PROTOCOL](docs/NATIVE_PROTOCOL.md) | the analyzer's serial commands, documented and observed |
| [PROTOCOL](docs/PROTOCOL.md) | the JSON-lines supervision protocol (simulation only) |
| [INTEGRATION](docs/INTEGRATION.md) | station integration proposal and the kiosk call |
| [RISKS](docs/RISKS.md) | risk register with status |
| [ROADMAP](docs/ROADMAP.md) | milestones M0–M6 and where they stand |
| [REFERENCES](docs/REFERENCES.md) | source register |
| [AGENTS](AGENTS.md), [HANDOFF](HANDOFF.md) | Alex's standing instructions and the M1 assignment |

## Known limits and open questions

- **Uncalibrated.** No open/short/load calibration exists. Every output says `UNCALIBRATED`, and
  the reference impedance is the tool's assumption (50 ohm by default), not the device's
  (BR-2026-12-07-03, ND-14).
- **RF-off is not independently verified.** No receiver, SDR or probe has observed the port
  (RF_PLAN §2, CAPABILITY_SURVEY ND-02). Whether RF stops after a sweep, after `off`, or at all
  before power is removed is NOT DETERMINABLE.
- **The dummy load reads about 57–59 ohm, not 50.** B03 read 58.8–58.9 ohm and B04-off read
  58.4–58.6 ohm at 14–15 MHz. BR-2026-12-07-05 read 56.9–57.6 ohm across 60 kHz–30 MHz, about
  57.3 ohm near 14–15 MHz. SWR against 50 ohm is about 1.14–1.18. The load is the owner's report
  and was not observed. Whether the offset belongs to the analyzer, the lead or the load, and why
  it moved about 1.5 ohm between runs, is NOT DETERMINABLE (BR-2026-12-07-05, CAPABILITY_SURVEY
  §7.5).
- **One unit, few observations.** The N+1 count with a trailing `OK` was seen in three sweeps
  (BR-2026-12-07-03, -04, -05). The profile stays `hardware_verified: false`.
- **Uno reset on open is unverified.** It is inferred from DTR only (DECISIONS D02).
- **ModemManager.** `ID_MM_DEVICE_IGNORE` is absent on the Uno. The gate was revised, not fixed
  (BR-2026-12-07-01).
- **AGENTS.md and HANDOFF.md are stale on these points.** Both files are Alex's instructions and
  are unchanged. These rulings override them, each for its stated scope only:
  - "M1 only", "No actual USB/serial ports ... or RF" (AGENTS.md:3-4) and "No real serial
    adapter" (HANDOFF.md:3): overridden for the kiosk host tool (DECISIONS "Host tool and serial
    adapter"), for the B03 sweep (DECISIONS "B03 override"), for bench dummy-load kiosk sweeps
    (DECISIONS "Rulings A and B", Ruling A) and for bench-standard and bench-coax kiosk sweeps
    (DECISIONS "Ruling C").
  - "Never flash the installed Uno bridge" (AGENTS.md:4) and "Preserve existing Uno passthrough"
    (HANDOFF.md:3): overridden for RigExpert's stock repeater only (DECISIONS "D01 update",
    "D01/D02/D03 update"). The Uno never held a passthrough: it held an HX711 program
    (BR-2026-12-07-02).
  - "No guessed stop command" (AGENTS.md:5): `off` is family-documented, not guessed, and was
    sent under Ruling B (DECISIONS "Rulings A and B").
  - "No ... active test without separate owner approval and independent safety review"
    (AGENTS.md:6): overridden for the B03 sweep (DECISIONS "B03 override"). For standing kiosk
    sweeps on the bench into the dummy load, the coordinator reads Ruling A as standing in for it,
    and reads Ruling C the same way for the bench standards and bench coax. The evidence basis is
    the standing file's attestation, which no software verifies (DECISIONS "Scope of Ruling A",
    "Scope of Ruling C"). That is **a reading, not Alex's words**.
- **Analyses have run on synthetic data and the B03 replay only.** No real calibration, cable or
  antenna sweep has been analysed ([ANALYSIS](docs/ANALYSIS.md) §8, VERIFICATION AN01–AN07).

## Licence

Licence pending owner selection (DECISIONS D11). No licence is implied. RigExpert's repeater
sketch declares no licence, so it is cited and not copied into this repo (DECISIONS, "Licence of
sources").

## References

[1] RigExpert Ukraine Ltd., *AA-30.ZERO*, GitHub repository RigExpertDev/AA-30.ZERO, commit
e3ae122. Licence: none declared. https://github.com/RigExpertDev/AA-30.ZERO

[2] RigExpert, "AA-30.ZERO specifications," product page. [Online]. Available:
https://web.archive.org/web/20250822222953/https://old.rigexpert.com/products/antenna-analyzers/aa-30-zero/specifications-zero/

[3] Rig Expert Ukraine Ltd., "AA-30 / AA-54 Antenna Analyzer User's manual." [Online]. Available:
https://web.archive.org/web/20241204022659/https://rigexpert.com/files/product_documentation/aa3054/aa-30-54-manual.pdf

[4] A. Antonov, "New firmware for AA-30 ZERO," RigExpert blog. [Online]. Available:
https://web.archive.org/web/20260207170909/https://old.rigexpert.com/new-firmware-for-aa-30-zero/
