# Risk register

| ID | Hazard | Mitigation/gate |
|---|---|---|
| R01 | PA or exciter RF damages analyzer | physically isolated initial fixture; independent rated protection for future sharing |
| R02 | Unverified isolation/relay weld/power loss | hardware failure-mode analysis and route feedback; no software-only interlock |
| R03 | FRX generates RF unexpectedly | explicit manual approval, bounded isolated scope; no startup sweep |
| R04 | No verified stop behavior | keep inhibit, quarantine; independent RF-off evidence |
| R05 | Uno reset or firmware loss | preserve installed bridge; verify USB/DTR behavior; no flash |
| R06 | TTL/RS232 or 5 V power mismatch | identify wiring/board, supply and levels; no assumed converter |
| R07 | N vs N+1 and old/partial data | verified profile, strict parser and completion state |
| R08 | Misleading derived SWR/accuracy | validity, calibration plane, uncertainty and range flags |
| R09 | Low-level match mistaken for high-power qualification | diagnostic-only output, separate PA/tuner validation |
| R10 | RF exposure, static/lightning or external transmitters | qualified isolation and installation review |
| R11 | Private station data or unintended scheduled operation | synthetic fixtures only, no automation, private logs outside Git |

All open until evidence recorded; critical RF protection blocks shared-antenna work. No hardware test results yet.

> *Superseded 2026-12-07: "No hardware test results yet" in the line above. Bench results now
> exist (BENCH_RECORD BR-2026-12-07-01 to -05). The status of each risk follows.*

## Status — 2026-12-07

| ID | Status | Evidence |
|---|---|---|
| R01 | **OPEN.** Procedure is the only control: bench, dummy load, no antenna, no transmitter path, as the owner attests under Ruling A. There is no hardware isolation, and no input rating is published. | DECISIONS "Rulings A and B"; CAPABILITY_SURVEY §7.1, ND-12 |
| R02 | **OPEN, and not exercised.** No route or switching hardware exists. It applies only if shared-antenna work starts. | HARDWARE.md:18 |
| R03 | **Reduced in software, open at power-up.** One `frx` per invocation, never at startup, no loop, schedule or retry. A token or the standing approval is required, and every real run, per-run token or standing, takes the same sweep lock; a held lock refuses with `BUSY`. Whether firmware 150 emits RF at power-up is NOT DETERMINABLE. *Updated 2026-12-07, when per-run-token runs gained the lock (DECISIONS "Sweep lock on every real run"). The old text read: "A token or the standing approval is required, and standing runs take a lock.", citing `serial_adapter.py:1-31`.* *Citation corrected 2026-12-07, when Ruling C lengthened the module docstring: it read `serial_adapter.py:1-35`.* | `serial_adapter.py:1-41`; tests A01, A02, A04, A08, T02; CAPABILITY_SURVEY §4.3, ND-02, ND-11 |
| R04 | **OPEN.** `off` after a COMPLETE sweep gets `OK` (two observations), which shows acceptance only. RF-off has never been independently observed (B04 WAIVED BY OWNER). Unplugging the Uno USB is the method. | BR-2026-12-07-03, -04, -05; DECISIONS D05 |
| R05 | **Changed.** "Preserve installed bridge; no flash" no longer describes the board: the Uno held an HX711 program and was reflashed with RigExpert's stock repeater by Alex's ruling. The backup is private, and the flash was verified by readback. The DTR reset on open is still unverified. | BR-2026-12-07-02; DECISIONS "D01/D02/D03 update", D02 |
| R06 | **Partly addressed.** A stock Uno R3 (USB `2341:0043`) carries the analyzer in the vendor's plug-on arrangement. Inference: the analyzer is powered from the Uno's USB-fed 5 V, which was not observed. One author calls the Uno's 5 V logic into the 3.3 V board "out of specification"; that is the author's claim. | BR-2026-12-07-01; RF_PLAN §1; CAPABILITY_SURVEY §4.2 |
| R07 | **Mitigated for firmware 150.** N+1 records followed by `OK` were seen in three sweeps, and the bench profile requires both. The strict parser, count check and quarantine are tested. The profile stays `hardware_verified: false`. | BR-2026-12-07-03, -04, -05; T06–T11 |
| R08 | **OPEN.** Readings are uncalibrated. The dummy load reads 56.9–58.9 ohm across runs (SWR about 1.14–1.18 against 50), and the cause is NOT DETERMINABLE. Every output is labelled `UNCALIBRATED`. | BR-2026-12-07-03, -05; CAPABILITY_SURVEY §7.5, ND-14 |
| R09 | **Mitigated by labelling.** `transmitter_permission` is always false. Results are diagnostic only. | `kiosk.py`; T20; SPECIFICATION AA-18 |
| R10 | **OPEN.** No antenna use is approved. Ruling A keeps antenna use out. | DECISIONS "Rulings A and B" |
| R11 | **Mitigated.** Raw logs, tokens and the flash backup stay under gitignored `bench/private/`, and the standing file under `config/local*`. Nothing is scheduled. | `.gitignore`; T20 |
