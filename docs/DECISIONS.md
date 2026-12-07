# Open decisions

| ID | Decision / required evidence |
|---|---|
| D01 | Uno model, actual bridge firmware/source/build, owner-supplied evidence; do not replace |
| D02 | actual UART selection, pin wiring, host baud/framing, USB bridge and reset behavior |
| D03 | analyzer firmware version and native command grammar/case/echo |
| D04 | N vs N+1, sample limit, frequency rounding, completion and timeouts |
| D05 | RF-off/abort behavior, independent measurement and safe recovery |
| D06 | supply, ground and isolation architecture |
| D07 | reference loads, calibration/measurement plane and uncertainty |
| D08 | safe external RF input/transient limits from manufacturer; do not infer from output |
| D09 | shared-antenna route/inhibit design or stay physically separate |
| D10 | host CLI/API and visualization needs, export storage/privacy |
| D11 | license and release policy |

Record decision, evidence, approval and linked tests; all unknown physical values remain null. Owner report O confirms existing Uno passthrough, not actual sketch or baud. No license implied.

## Evidence recorded 2026-12-07

- **D01, bridge firmware.** Alex ruled on 2026-12-07, in the question dialog, that the Uno runs RigExpert's stock AA-30.ZERO Uno passthrough example ("Stock RigExpert example"). The firmware was not read back, so this is owner evidence, not a measurement. Two stock variants exist, and which one is installed is NOT DETERMINABLE:
  - The official repo sketch [1] uses SoftwareSerial.
  - The manufacturer page [2] compiles with `HW_SERIAL` defined. It copies pins directly, D4 to D1 and D0 to D7, and calls no `Serial.begin`. Its `#else` branch matches [1].
- **D02, host baud.** 38400 8N1 on the Uno's hardware `Serial` (D0/D1, USB), per `AA-30_ZERO_serial_repeater.ino:16` `Serial.begin(38400)` in [1].
  - The analyzer side is SoftwareSerial at 38400, RX on D4 and TX on D7 (`:11`, `:14`). This matches the analyzer's default UART2, with TX2 on D4 and RX2 on D7 [2].
  - The `HW_SERIAL` variant in [2] does not set a rate. It is rate-transparent, so the host must also run at the analyzer's 38400.
  - The 115200 figure in [2] appears only in a Processing host sample; the repo's Processing sketch [1] opens the port at 38400.
  - The local schematic (`rigexpert_aa-30-zero_schematic.pdf`, msc-handoff manuals) shows UART1 and UART2 nets and a selector, and gives no rate.
  - Still unverified: the actual jumper position, the 8N1 framing and the reset behaviour on this unit. The Uno USB identity is in BENCH_RECORD BR-2026-12-07-01.
- **D03.** Firmware version: not established, because B02 was NOT RUN. *Superseded the same day:* B02 ran once, and the analyzer gave no reply to `ver` (BENCH_RECORD BR-2026-12-07-01). The firmware version, command case and echo are still not established.
- **Bench tool dependency.** pyserial (3.5, distro) is for the bench tool, and the M1 core stays stdlib-only. No bench tool was written, because B02 was held. *Superseded the same day:* `host/bench_b02_ver.py` was written and run once, after the coordinator revised the gate.
- **Licence of sources.** [1] declares no licence, so it is cited by URL and not filed here. [2] is a manufacturer web page, so it is cited, not copied.

[1] RigExpert Ukraine Ltd., "AA-30.ZERO", GitHub repository RigExpertDev/AA-30.ZERO, no licence declared, commit e3ae122. https://github.com/RigExpertDev/AA-30.ZERO

[2] RigExpert, "Getting started with the ZERO", web page. https://old.rigexpert.com/products/antenna-analyzers/aa-30-zero/getting-started-with-the-zero/ (fetched via the Wayback Machine snapshot 20260716105137, because the live page returns HTTP 403)

## D01 update — 2026-12-07

- **Flash ruling, Alex's, 2026-12-07, question dialog (relayed by the coordinator):** "flash it with the standard template rig expert suggests". For RigExpert's `AA-30_ZERO_serial_repeater.ino` only, this overrides the repo's "never flash the installed Uno bridge" (AGENTS.md:4, SPECIFICATION AA-02). AGENTS.md is unchanged.
- **Evidence that supersedes the 2026-12-07 "stock example installed" entry above.** A flash readback (BENCH_RECORD BR-2026-12-07-02) shows the Uno holds a load-cell calibration program with HX711 strings. It does not hold a RigExpert bridge. Owner report O1 and the "Stock RigExpert example" ruling therefore do not describe the installed firmware.
- **Effect on D02.** The installed program's serial rate is NOT DETERMINABLE. 38400 remains the stock bridge's rate, not this board's current rate.
- **Status.** The flash was held before any write, pending the owner's decision with this evidence. The backup is kept privately.

## D01/D02/D03 update — 2026-12-07, after the flash

- **D01.** Alex ruled, with the HX711 backup evidence in front of him: "It's the analyzer's Uno: flash". The Uno now runs RigExpert's stock `AA-30_ZERO_serial_repeater.ino`, commit e3ae122, built with arduino:avr 1.8.8 (3120 bytes). This was read back and verified against the build hex (BENCH_RECORD BR-2026-12-07-02). The previous program is kept as a private backup.
- **D02.** Host 38400 8N1 is now measured: B02 got a valid reply at that rate. The analyzer side is the sketch's SoftwareSerial, RX on D4 and TX on D7. Inference: because a reply arrived over D4/D7, the analyzer is on its default UART2. The jumper was not inspected. The reset behaviour is still unverified.
- **D03.** `ver` returned `AA-30 ZERO 150` with CRLF, no echo, and accepted lowercase. The firmware string is "150". Case handling for other commands and their echo behaviour are not established, and fq, sw and frx stay held.

## B03/B04 ruling — 2026-12-07

- **Alex, 2026-12-07, in his own words, relayed by the coordinator:** "no need to be so worried, I have used this device before. plese proceed. it i need to i wull unplug it."
- **Coordinator's reading, not his words.** This approves B03, the first sweep (`fq14500000`, `sw1000000`, `frx2`) into the dummy load, as drafted in RF_PLAN.md §3. Alex is the RF-off method, by unplugging the Uno's USB. He accepts that no independent RF observer exists today.
- **B04 is WAIVED BY OWNER, not passed.** There is still no independent RF-off evidence, and whether RF stops after FRX remains NOT DETERMINABLE.
- **Tool.** `host/bench_b03_sweep.py` requires a single-use token naming this ruling and consumes it before opening the port. It was not run when written. The run waits for the coordinator's go after the RF_PLAN review.

## B03 override of repo safety clauses — 2026-12-07, this one sweep only

- **Override.** A separate review of RF_PLAN.md raised gate objections. The coordinator ruled that Alex's verbatim B03 ruling above answers them and overrides them for the single B03 sweep (`fq14500000`, `sw1000000`, `frx2`, into the dummy load). The clauses overridden are:
  - AGENTS.md:4: "M1 is offline host simulation only ... or RF."
  - AGENTS.md:6: "No physical connection or active test without separate owner approval and independent safety review."
  - SPECIFICATION.md:13 (AA-07): "independently observed safe isolated route, transmitter inhibit and no external RF before ... sweep permission."
  - SPECIFICATION.md:20 (AA-14): "No assumed FRX abort command or RF-off confirmation ... Maintain inhibit until independently safe."
  - HARDWARE.md:18: the RF safety boundary.
- **Scope of the override.** It covers no other sweep and no other stimulus. AGENTS.md is unchanged.
- **N vs N+1.** The sources conflict:
  - RigExpert's FRX10 example returns 11 rows, which is N+1 ([2], `wb_old.html.txt:127-148`).
  - WB9RAA's sketch on the same page says "frx3 returns 3 lines BEGIN,CENTER,END", which is N (`wb_old.html.txt:454`).

  The tool therefore accepts 2 or 3 records for `frx2` and reports which it saw. A trailing `OK` is recorded as a trailing reply, not as a malformed record.

- **D04 evidence (B03, 2026-12-07).** `frx2` with `fq14500000` and `sw1000000` returned 3 records, at 14.0, 14.5 and 15.0 MHz, followed by `OK` (BENCH_RECORD BR-2026-12-07-03). This is N+1 inclusive for firmware 150, from one observation. `fq` and `sw` each returned `OK`, with no echo.
- **D05.** Whether RF stops after the trailing `OK` is NOT DETERMINABLE, because there was no independent observer.

## Host tool and serial adapter — 2026-12-07

- **Scope.** Alex chose "Build the kiosk host tool" on 2026-12-07, relayed by the coordinator in the worker brief. The brief asks for a real serial adapter. HANDOFF.md says "No real serial adapter", and the brief supersedes it for this branch only. HANDOFF.md is unchanged.
- **Dependency.** `host/greybeard_aa30zero/serial_adapter.py` is the only module that imports pyserial, and it does so only inside `PySerialTransport.open()`. The rest of the package uses the standard library only. T20 and `tests/test_serial_adapter.py` check both rules.
- **Run discipline.** The adapter runs one sweep per explicit call:
  - It needs a per-run approval token. The token is validated, then consumed after the pre-open checks and before the open, as in `bench_b03_sweep.py`.
  - It takes an explicit port only, with no enumeration.
  - It never sweeps at startup, and never loops, schedules or retries.
- **D10 (host interface).** The kiosk interface is `python3 -m greybeard_aa30zero sweep`, as described in host/README.md. Integration into greybeard-ale-public is described there and is not built.
- **Open.** Running the adapter against the device is a new RF stimulus, and the B03 override covers no other sweep (see "B03 override" above). A real run needs Alex's approval for that run. The token's attestations record the bench conditions from RF_PLAN.md §3. They are not independent evidence of isolation or RF-off (D05 still stands).

## Rulings A and B — 2026-12-07

Alex ruled both in his question dialog on 2026-12-07, relayed by the coordinator (ymir) in the worker brief. Each is recorded as the option he chose. The option text is the coordinator's wording, not his sentence; his act was choosing it.

- **Ruling A, option chosen: "Standing: manual, dummy load".** The option read: "Any sweep a person triggers from the kiosk is approved while the analyzer sits on the bench into a dummy load. One sweep per click: no schedule, no loop, no retry. Antenna use stays out."
- **Ruling B, option chosen: "Test once, dummy load".** The option read: "One session: a small frx into the dummy load, then `off`, with every byte logged. If it acks, the kiosk gains a software stop after each sweep. You stay the backstop by unplugging."

**How Ruling A is implemented (coordinator's brief):**
- A standing-approval file, `config/local-standing-approval.json`, is an alternative to the per-run token. It is gitignored by `config/local*`, and only the coordinator creates it. `config/standing-approval.example.json` shows its shape.
- The file names the ruling and the attestation "bench, dummy load, no antenna, no transmitter path". It is not consumed.
  > **Widened 2026-12-07 by Ruling C** (see "Ruling C" below). The file may instead carry the Ruling C form. A Ruling A file stays valid and still covers only the dummy load. The text above is kept.
- A standing run still makes one sweep per invocation. It takes a lock (`config/local-sweep.lock`, `fcntl.flock`, non-blocking), so two runs cannot overlap. A held lock refuses the run with `BUSY`. Nothing waits, retries, loops or schedules.
- Every kiosk result's JSON carries `approval_basis`. The per-run token path is unchanged.
- **Inference, not part of the ruling:** the file is a record of the ruling, not evidence of the bench state. Whether the analyzer is on a dummy load at the moment of a click is NOT DETERMINABLE from software (AGENTS.md:6). Alex's own option text sets that condition.

**Ruling B** is carried out as gate B04-off, BENCH_RECORD BR-2026-12-07-04, with the tool `host/bench_b04_off.py`. It overrides AGENTS.md:5 ("No guessed stop command") and the "refuse `OFF`" recommendation in CAPABILITY_SURVEY §3.5, for this one session only. `off` is the family-documented command (CAPABILITY_SURVEY §3.1, row `OFF`), not a guess. `ON` stays unsent.

**Ruling B result and the kiosk `off` step.** B04-off ran once. Firmware 150 replied `OK\r\n` to `off`, about 20 ms after the send, following a complete `frx2` (BENCH_RECORD BR-2026-12-07-04). The condition in Ruling B ("If it acks") is therefore met.
- The adapter gains `--off-after-sweep`, which sends `off` once, only after a COMPLETE sweep.
- It is off by default. That `off` is acknowledged rests on this one observation, and the analyzer's reply proves only that the command was accepted.
- D05 is unchanged: whether RF stops after `off` is NOT DETERMINABLE without an independent observer, and Alex, unplugging the USB, stays the backstop.

## Analyzer firmware ruling — 2026-12-07

- **Alex ruled in his question dialog on 2026-12-07, relayed by the coordinator (ymir). This is the option he chose, not his sentence: "Stay on 1.5 (Recommended)".** The option read: "The kiosk does channel checks with narrow sweeps. No adapter or risk to the analyzer. Revisit if you want VHF use." The option text is the coordinator's wording. His act was choosing it.
- **Effect.** The analyzer stays on its installed firmware, `AA-30 ZERO 150` (BENCH_RECORD BR-2026-12-07-02). Inference: that is firmware 1.5 (CAPABILITY_SURVEY §2, ND-08). No update is planned, through the Uno or through a USB-to-UART adapter.
- **Conditional element.** The option text names a revisit trigger: VHF use. Inference: use above 30 MHz would probably need firmware 2.0 (CAPABILITY_SURVEY §4.4, U21). This entry records the trigger, not whether it has fired.
- It agrees with AGENTS.md:4 ("Never flash ... analyzer") and SPECIFICATION AA-02.

## Scope of Ruling A — 2026-12-07, coordinator's reading

**This entry is the coordinator's (ymir) reading of Ruling A. It is not Alex's words.** His act was choosing the option "Standing: manual, dummy load", whose text read: "Any sweep a person triggers from the kiosk is approved while the analyzer sits on the bench into a dummy load. One sweep per click: no schedule, no loop, no retry. Antenna use stays out." (see "Rulings A and B" above).

- **Reading.** Ruling A approves standing kiosk sweeps on the bench into the dummy load. For that scope only, it stands in for the independent safety evidence that AGENTS.md:6 ("No physical connection or active test without separate owner approval and independent safety review") and SPECIFICATION AA-07 ("independently observed safe isolated route, transmitter inhibit and no external RF before ... sweep permission") require. This is the same way the "B03 override" above stood in for them for the single B03 sweep.
- **Evidence basis.** The attestation in the standing file, "bench, dummy load, no antenna, no transmitter path", is the evidence basis. Nothing in software verifies it. The kiosk's real `sweep` path reads no route, inhibit or RF observation (host/README.md; `host/greybeard_aa30zero/serial_adapter.py`).
- **Limits, from the option text.** Antenna use stays out. There is one sweep per click, with no schedule, loop or retry. The reading does not address per-run token sweeps. AGENTS.md and SPECIFICATION.md are unchanged.

> **Superseded in part 2026-12-07 by Ruling C** (see "Ruling C" below). Ruling C widens the standing approval from the dummy load to the bench standards and bench coax its option names. This reading of Ruling A is kept as written. It is not restated for Ruling C here; see the open item under "Ruling C".
>
> **Updated 2026-12-07:** the coordinator's reading for Ruling C is now recorded in "Scope of Ruling C" below. It applies this reading in the same way.

## READY requires the safe fixture — 2026-12-07

- **Defect.** The supervisor entered READY as soon as `ver` was identified, whatever the safety observation said. `jsonl --scenario unsafe` therefore reported READY, and only `measure` refused.
- **Spec text.** SPECIFICATION.md, Model: "READY (profile and safe fixture valid; no sweep yet)". AA-08: "Any stale/invalid interlock ... latches fault". AA-19: "No auto rearm ... explicit safe acknowledgement only". The spec does not say what state holds an identified session whose fixture is unsafe, or what happens when the fixture becomes unsafe in READY.
- **Reading taken, the stricter one:**
  - Identification promotes to READY only if the independent safety observation is valid at that moment. Otherwise the supervisor stays in CONFIGURE, and `measure` refuses with the safety reason (`INTERLOCK_OPEN`, `ROUTE_UNKNOWN` or `RF_UNKNOWN`). The jsonl `configure` reply is `ok:false` with that reason.
  - Nothing promotes CONFIGURE to READY on its own, even when the observation turns safe. Only an explicit `configure`, which re-identifies, can reach READY.
  - A safety loss while READY latches FAULT with the safety reason (AA-08). The check runs first on every operation, `status` included, and on every poll (event order: fault/inhibit first). Only `acknowledge` leaves FAULT, to DISARMED.
  - An unsafe observation in DISARMED or CONFIGURE is not a fault. Neither state permits a sweep, and the boot default is UNKNOWN.
- **Tests.** `tests/test_ready_requires_safety.py`.

## Sweep lock on every real run — 2026-12-07

- **Defect.** Only standing runs (Ruling A) took `config/local-sweep.lock`. A per-run-token run took none, so it could overlap a standing run or another token run.
- **Change.** Every real sweep takes the same non-blocking lock for the whole run, and a held lock refuses with `BUSY`. Nothing waits, retries or loops. A token run validates its token first and then takes the lock, before the pre-open checks and before it consumes the token, so `BUSY` never burns a token. `approval_basis.lock` names the lock on both paths.
- **Tests.** `tests/test_sweep_lock_all_runs.py`. The existing token-path tests now pass a lock under `<worktree>/.tmp`, so the suite never creates `config/local-sweep.lock`.

## Offline analyses — design choices, 2026-12-07, branch feat/analysis

- **Scope.** The coordinator's brief relays Alex's "we want to fully utalize this tool". It asks for the host-only analyses the survey rates documented or community-proven (CAPABILITY_SURVEY §5, §10): U04, U01/U03, U02 planning, U05, U06/U08/U09 and U10. They are pure functions over saved records, behind `analyze`. The method, formulas and sources are in docs/ANALYSIS.md.
- **No sweep from analysis code.** No analysis module imports the sweep path (`serial_adapter`, `kiosk`, `transport`, `transaction`, `supervisor`) or `os`/`subprocess`, and none writes a file. AN07 checks both. A calibration or a baseline is printed, and the operator saves it.
- **Strict inputs.** Every record is re-parsed by `records.parse_record`. Only COMPLETE, unquarantined sweeps are analysed, up to 1001 points.
- **Calibration: exact frequencies or refuse.** Error terms exist only at the standards' common grid. A DUT with any uncovered frequency is refused (`FREQUENCY_NOT_COVERED`), never interpolated or extrapolated. Results are CALIBRATED only then. Mixed simulated/real provenance or profiles are refused. Standards are ideal open and short, and an ideal or stated-R load. The reference plane must be named. Corrected |Gamma| > 1 is flagged, not clamped.
- **No invented thresholds.** The baseline tolerance (`--tol-gamma`) is required, because repeatability is ND-14. The channel pass limit is optional, and without it there is no verdict. The default SWR bandwidth threshold of 2.0 follows [3] of the survey.
- **U02 is planning only.** The planner prints sweep arguments with no approval flag, because Ruling A covers the bench dummy load and "Antenna use stays out". No batch runner is built. Whether one operator action may run a channel list is open for Alex.
- **TDR.** Bandpass works on any uniform grid; lowpass needs a harmonic grid (`tdr-plan`). The lowpass DC term is extrapolated and flagged (`DC_EXTRAPOLATED`). The step sum starts in the last 1/8 of the period (negative time), and the stated range shrinks to match. Every TDR output carries "low resolution: ~c*VF/(2*span)".
- **Synthetic fixtures** (`analyze synth`) are labelled `simulated`, `synthetic`, profile `synthetic`, and carry their model. They are refused when mixed with real sweeps.
- **Open (NOT DETERMINABLE).** Whether sweeps into open or short standards or a disconnected cable fall within Ruling A's "into a dummy load". Which physical standards exist at the bench. Whether firmware 150 reports an open standard inside the published R/X range.
  > **Superseded in part 2026-12-07 by Ruling C** (see "Ruling C" below). The first question is answered: a standing approval in the Ruling C form covers sweeps into an open, a short, a 50 Ω load, or bench coax open or terminated in a resistor. Ruling A alone still covers only the dummy load. Which standards exist at the bench, and the open-standard range, stay open. The text above is kept.

## Ruling C — 2026-12-07

Alex ruled in his question dialog on 2026-12-07, relayed by the coordinator (ymir) in the worker brief. This is the option he chose, not his sentence. The option text is the coordinator's wording; his act was choosing it.

- **Ruling C, option chosen: "Extend to bench standards (Recommended)".** The option read: "Standing approval also covers kiosk sweeps into an open, a short, a 50 Ω load, or a coax with no far-end connection or with a resistor on it. Still bench only, one sweep per click, never an antenna or transmitter path."
- **It widens Ruling A.** Ruling A's text, in "Rulings A and B" above, is kept, and a Ruling A standing file stays valid.

**How Ruling C is implemented (coordinator's brief):**
- `config/local-standing-approval.json` matches either form exactly: the Ruling A form, unchanged (`config/standing-approval.example.json`), or the Ruling C form (`config/standing-approval-c.example.json`). The Ruling C form names "Ruling C", carries the option label and option text verbatim, adds `"widens": "Ruling A"`, and has the attestation "bench, standards or dummy load or bench coax, no antenna, no transmitter path". An optional `note` is allowed in both. The file is read as UTF-8, so the Ω may be a literal or `\u03a9`.
- A real `sweep` takes an optional `--fixture` naming what is on the port: `dummy-load`, `open`, `short`, `load`, `coax-open` or `coax-terminated`. With no `--fixture`, the fixture is `dummy-load`, so existing calls are unchanged.
- Under Ruling A, only `dummy-load` is accepted. Under Ruling C, any of the six is. A per-run token attests `isolated_dummy_load`, so it accepts only `dummy-load`. A fixture outside the ruling is refused with `APPROVAL_REQUIRED` before the lock and before the port opens, and a token is not consumed. An unknown fixture is refused with `BAD_RANGE`.
- The fixture is recorded in `approval_basis.fixture` and `metadata.fixture`, with `name`, `defaulted`, `verified_by_software: false` and a notice. `approval_basis.ruling` and `metadata.approval_ruling` name the ruling the sweep ran under (`null` for a per-run token).
- **The fixture is a label and attestation only.** Software cannot verify what is on the port (AGENTS.md:6). The output says so.
- **Tests.** `tests/test_standing_ruling_c.py`.
- **Open, for the coordinator.** Whether the "Scope of Ruling A" reading (the standing approval stands in for the evidence AGENTS.md:6 and SPECIFICATION AA-07 require) extends to Ruling C's fixtures is not recorded. This entry does not make that reading.
  > **Answered 2026-12-07 by the coordinator** (see "Scope of Ruling C" below). The text above is kept.

## Scope of Ruling C — 2026-12-07, coordinator's reading

**This entry is the coordinator's (ymir) reading of Ruling C. It is not Alex's words.** His act was choosing the option "Extend to bench standards (Recommended)", whose text read: "Standing approval also covers kiosk sweeps into an open, a short, a 50 Ω load, or a coax with no far-end connection or with a resistor on it. Still bench only, one sweep per click, never an antenna or transmitter path." (see "Ruling C" above).

- **Reading.** Ruling C's option text extends the same standing approval to the bench standards and the bench coax, under the same limits. So the "Scope of Ruling A" reading applies to Ruling C in the same way. For that scope only (bench; an open, a short, a 50 Ω load, the dummy load, or bench coax open or terminated in a resistor), the standing approval stands in for the independent safety evidence that AGENTS.md:6 and SPECIFICATION AA-07 require.
- **Evidence basis.** The attestation in the standing file, "bench, standards or dummy load or bench coax, no antenna, no transmitter path", together with the operator's `--fixture` label. Nothing in software verifies either.
- **Limits, from the option text.** Bench only, one sweep per click, never an antenna or transmitter path. The reading does not address per-run token sweeps, which still accept only the dummy load. AGENTS.md and SPECIFICATION.md are unchanged.
