# AA-30.ZERO capability survey

Status: documentation only. Nothing in this file authorises a test, a command, a connection or a
firmware change. Every use listed here is a candidate until Alex approves bench work for it.
The standing rules in `AGENTS.md` still bind: FRX is active RF generation, no periodic scans, no
automatic switching or tuning, no sweep retries, no guessed stop command, and the analyzer must
never see transmitter power.

Survey date: 2026-12-07. No serial port was opened and nothing was sent to the Uno or the
analyzer while this survey was written.

## 1. Scope and method

The unit is the original RigExpert AA-30.ZERO (not the ZERO II). It answers `ver` with
`AA-30 ZERO 150` through an Arduino Uno running RigExpert's stock serial repeater at 38400 baud
(`docs/BENCH_RECORD.md`, BR-2026-12-07-02).

Sources searched: the RigExpert site (through Internet Archive snapshots, because the live site
refuses automated fetches), RigExpert's GitHub organisations, GitHub projects that drive an
AA-30.ZERO or a handheld AA-30/AA-54, a QRZ forum thread, a magazine review, and two component
documents. 35 sources were read in primary form. One more (groups.io) could only be seen through
search-engine summaries and is flagged wherever it is used [35]. No QST or QEX article, eHam
review or Reddit thread with AA-30.ZERO protocol content was found.

Ratings used for each item:

| Rating | Meaning |
|---|---|
| Documented | A vendor document states it for the AA-30.ZERO. "Documented (family)" means the vendor states it for the AA analyzer family or the handheld AA-30, not for the ZERO by name. |
| Community-proven | Published code or a published report claims it working on an AA-30.ZERO. The claim is the author's; this survey did not test it. |
| Speculative | The method is sound in principle, but no source shows it done on an AA-30.ZERO. |

"Bench-confirmed" is used only for facts already recorded in `docs/BENCH_RECORD.md` on this unit.

Where the sources do not settle a point for firmware 150, the text says NOT DETERMINABLE and
section 9 says what would answer it.

## 2. The unit and what "150" means

- The vendor's family protocol page gives the `VER` reply as "AA-x y" and describes it as
  "returns analyzer type and firmware version" [1]. So `150` is the firmware version field.
  Documented (family).
- AntScope2 inserts a "." after the first digit of a three-character version, so it would show
  150 as 1.50 [18, `settings.cpp:519-524`]. The oldest firmware file the vendor published for
  the ZERO is `fw_AA_30_ZERO_ver.1.5.bin`, dated 2017-11-27 [8]. Inference: 150 is firmware 1.5,
  the first public release.
- Published firmware files: 1.5 (2017-11-27), 1.6 (2018-07-23), 1.7 (2018-08-20),
  1.8 (2018-08-22), 1.9 (2018-09-24), and a `latest/` directory dated 2020-02-05 [8]. The vendor
  announced version 2.0 on 2020-02-05 [2]. Release notes for 1.6 to 1.9 were not found:
  NOT DETERMINABLE.
- A project on firmware 2.0 reports the reply `AA-30.ZERO 200` (a dot, not a space) [21].
  AntScope2 carries two model entries, "AA-30 ZERO" limited to 60 kHz to 30 MHz and "AA-30.ZERO"
  limited to 60 kHz to 170 MHz [18, `analyzer/analyzerparameters.h:343-344`]. Inference: the
  identification string changed with firmware 2.0, and software that matches on the string treats
  the two differently. One community parser expects exactly the form `AA-30 ZERO <digits>` [28].
- Three observations in this survey come from that one project, on firmware 2.0 over a
  hardware UART [21]: the ceiling of about 700 points, the changed identification string, and
  the need for `ON` before a sweep. None of the three was observed on firmware 150 through the
  Uno bridge, and none should be assumed to hold there.
- The vendor describes the board as "a standard AA-30 analyzer only without enclosure, LCD
  display and keypad" [4]. The schematic shows an STM32F070CBT6 controller, an Si5351A clock
  generator, a 74AC04 buffer, an ADG779 switch, an SA612A mixer and an LMV324 filter stage [6].
  The handheld AA-30 manual says its output above 10 MHz is taken from the third harmonic [7],
  while the Si5351A reaches 200 MHz directly [15]. Inference: the generator differs, so
  handheld behaviour does not transfer automatically.
- Published limits: 0.06 to 30 MHz, 1 Hz frequency entry, 25/50/75/100 ohm reference systems,
  SWR 1 to 100, R 0 to 10000 ohm, X within plus or minus 10000 ohm, square-wave output at
  +13 dBm, 5 V supply at up to 150 mA, 0 to 40 degrees C [5]. The product is discontinued [36].

## 3. Commands beyond `ver`, `fq`, `sw`, `frx`

The only ZERO-specific vendor documents show `VER`, `FQ`, `SW` and `FRX` [2], [3]. Everything
else below comes from the vendor's family-wide protocol page [1] or from software that talks to
the ZERO. The family page does not say which commands the ZERO implements, and nothing found
says which of them firmware 150 implements. Treat every row as a candidate.

### 3.1 Command table

| Command | What the source says | Evidence | Rating | On firmware 150 |
|---|---|---|---|---|
| `ON` | "turn on the RF board of the analyzer", reply `OK` | [1]; sent before sweeps by handheld tools [32], [33], [34] and by a ZERO project on firmware 2.0 [21] | Documented (family); community-proven on firmware 2.0 | NOT DETERMINABLE. B03 returned data without `ON` (`docs/BENCH_RECORD.md`, BR-2026-12-07-03). |
| `OFF` | "turn off the RF board of the analyzer", reply `OK` | [1]; AntScope2 sends `off` when a measurement is stopped [18, `analyzer/baseanalyzer.cpp:100`]; an ESP8266 logger sends it to a ZERO at start-up [22, `aa.lua:23`] | Documented (family); community use on a ZERO | NOT DETERMINABLE whether it is accepted, and whether it removes RF from the port. *Update 2026-12-07:* accepted with `OK` on firmware 150 after a completed `frx2`, from one observation (`docs/BENCH_RECORD.md`, BR-2026-12-07-04). Whether it removes RF from the port is still not independently verified. |
| any byte during a running command | "When a command is running, sending any character will abort it." | [1]; a Swift client describes `off` as the way it aborts a sweep [20] | Documented (family) | NOT DETERMINABLE. |
| `frx0` with `sw0` | one measurement at the centre frequency | [2]: version 2.0 "added the ability to measure at a single frequency"; the vendor Arduino library uses it and needs firmware "no lower than version 2.0" [10], [25] | Documented for firmware 2.0 | NOT DETERMINABLE. The vendor's 2017 Processing sketch already sends `SW0` at start-up [3], [17], which predates 2.0. |
| `GET` | "output 12 ADC values at single frequency"; "Internal format, use FRXn instead." | [1] | Documented (family) | NOT DETERMINABLE. No ZERO project uses it. |
| `GTn` | the same 12 raw values at n+1 steps | [1] | Documented (family) | NOT DETERMINABLE. |
| `DEx` | "set measurement delay to x relative units (x=1000 by default)", listed under "Internal commands (used for testing)" | [1] | Documented (family) | NOT DETERMINABLE, including whether a changed value persists. |
| `PHx`, `Kx`, `AMx` | reference phase, detector input select, output amplitude; marked AA-200, AA-230 and AA-230PRO only | [1] | Documented for other models | Not applicable by the vendor's own note. |
| `EFRX`, `FDB` | alternative sweep requests AntScope2 can send in place of `FRX` | [18, `analyzer/baseanalyzer.cpp:50-55`]; [20] | Seen in vendor source, undocumented | NOT DETERMINABLE. Meaning not documented anywhere found. |
| `ping` | sent by AntScope2 during connection | [18, `analyzer/com_analyzer.cpp:1119`] | Seen in vendor source | NOT DETERMINABLE. |
| `FLASHH`, `FLASHFRXn` | read stored graph headers and stored graphs; "except for AA-30" | [1] | Documented (family) | Inference: no use. The ZERO has no display or keypad to store graphs with [4]. |
| `FLASHR`, `FLASHRn` | read the data memory | [1] | Documented (family) | NOT DETERMINABLE. |
| `FLASHW` | "write back to the graph memory" | [1] | Documented (family) | Never send. See 3.5. |
| `FLASHE` | "erase all graphs" | [1] | Documented (family) | Never send. See 3.5. |
| `FLASHS` | "reset the analyzer" | [1] | Documented (family) | Never send. See 3.5. |
| `BOOTLOADER` | puts the ZERO into its firmware loader | [18, `analyzer/updater/aa30zerofirmwareupdater.cpp`] | Seen in vendor source | Never send. See 3.5 and 4.4. |
| unknown text | reply `ERROR` | [1], [2] | Documented | NOT DETERMINABLE on 150; not exercised at the bench. |
| `nan` in a record | returned "if the value cannot be evaluated" | [1] | Documented (family) | Host must reject, not clamp (`AGENTS.md`). |

No LED command, no power-off or sleep command other than `OFF`, and no continuous-carrier command
was found in any source.

### 3.2 Stopping RF: what was found

`docs/NATIVE_PROTOCOL.md` records that the ZERO page documents no stop command. This survey found
three candidates, all family-level:

1. `OFF`, which the vendor's recommended sequence places after every sweep:
   `ON`, `FQ`, `SW`, `FRX`, `OFF` [1].
2. Any byte sent while a command runs [1].
3. Natural completion of the sweep.

None is confirmed for firmware 150. A reply of `OK` to `OFF` would show only that the command
parsed. It would not show that the Si5351A output stopped. The Si5351A has output-enable
control [15], so the hardware can switch its output off, but nothing found says when the
firmware does so. AGENTS.md forbids a guessed stop command, so these stay candidates.
What would settle it is in section 9 (ND-01, ND-02, ND-03).

Note the conflict between projects: on firmware 2.0 one author found that "without ON the AA-30
returns no measurement data" [21], while this unit returned data without `ON`
(BR-2026-12-07-03). Inference: `ON`/`OFF` handling differs between 1.5 and 2.0, or the 1.5
RF section is enabled by default. Either reading makes the RF state after a sweep on this unit
more uncertain, not less.

### 3.3 Sample count and where the points fall

The vendor states `FRXn` returns n+1 points [1], [2]. This unit returned three records for
`frx2`, at the centre minus half the span, the centre, and the centre plus half the span
(BR-2026-12-07-03). Two clients agree on n+1 [20], [23]. One vendor-hosted sketch comment says
"frx3 returns 3 lines" [3], which conflicts; the bench record on this unit is the better evidence.

Consequence for the host tool (arithmetic from the bench record): points fall at
centre - span/2 + k * span/n for k = 0..n. An even n puts one record exactly on the centre
frequency. An odd n never does.

### 3.4 Framing and timing reported by others

| Observation | Source | Rating |
|---|---|---|
| Commands are not case-sensitive; end a line with CR or LF "but not both" | [1] | Documented (family) |
| The ZERO examples and the vendor library end lines with CR LF or with LF alone | [3], [25] | Documented |
| AntScope2 ends commands with CR and accepts any line containing `OK` | [18] | Seen in vendor source |
| This unit accepts lower case, does not echo, and replies with CR LF | `docs/BENCH_RECORD.md` | Bench-confirmed |
| A C client waits 2 s after opening the port before `ver` ("1 sec is NOT enough") and 1 s between commands | [27] | Community-proven. Inference: the wait covers the Uno's reset when the port opens. |
| On firmware 2.0 over a hardware UART, back-to-back `fq`/`sw`/`frx` lost the sweep request; gaps of 300 to 400 ms cured it | [21] | Community-proven |
| The first bytes after a silence are the ones a software UART corrupts; stray bytes appear when the board is handled | [20] | Community-proven |
| A 500-point sweep is about 12 kB of text over about three seconds | [20] | Community-proven |
| An all-band sweep from 160 m to 10 m took "about 25 seconds" | [3] | Documented (vendor-hosted user sketch) |
| `frx2` exchange completed in 244 ms; `ver`, `fq` and `sw` each answered in about 20 ms; each command was sent as soon as the previous reply arrived, with no added gap | `docs/BENCH_RECORD.md`, BR-2026-12-07-03 | Bench-confirmed, one run |
| Timeouts in use: 500 ms per line [22]; 1 s per reply [20]; 8 s for a silent sweep [19], [21] | as cited | Community-proven |

### 3.5 Strings the host tool must never send

Recommendation, not a tested result. The host tool should refuse these outright, in any case and
with any terminator, because each either changes stored state or leaves the analyzer in a mode
the Uno bridge cannot recover:

- `BOOTLOADER`. It switches the ZERO to a 115200 baud binary loader [18]. The stock bridge runs
  the analyzer side at 38400 over a software UART [17], so the host could no longer talk to it.
- `FLASHE`, `FLASHW`, `FLASHS` [1].
- `PH`, `K`, `AM`, `DE` followed by a number [1]. These are test commands.

The tool should also refuse `ON`, `OFF`, `GET`, `GT`, `EFRX`, `FDB`, `FLASHR`, `FLASHH`,
`FLASHFRX` and `ping` until a bench record covers each one.

*Update 2026-12-07:* a bench record now covers `OFF`. B04-off sent `off` once after a completed
`frx2`, and firmware 150 replied `OK` (`docs/BENCH_RECORD.md`, BR-2026-12-07-04). The kiosk may
therefore send `off` once after a COMPLETE sweep, behind `--off-after-sweep`, which is off by
default. That `OK` shows only that the command was accepted, not that RF stopped. The other
strings in the list above stay refused.

## 4. Board features

### 4.1 LEDs

The specification lists four LEDs [5]. The schematic shows four nets named LED 1 to LED 4 on
controller pins PA1 to PA4, plus power LEDs [6]. The getting-started page says only "Notice the
flashing LED at the PC board" while a sweep runs [3]. No command controls them and no source
states what each one means: NOT DETERMINABLE. A flashing LED is not evidence that RF is on or
off.

### 4.2 Second UART

The board has two UARTs. The vendor page gives them as "UART1 (pins 0/TX1 and 2/RX1)" and
"UART2 (pins 4/TX2 and 7/RX2)" [3]. "By default, UART2 is used", and solder jumpers select the
other [3]. The stock repeater uses UART2 through a software serial port [17]. One project
describes UART1 as D0/D1 and wires it that way to an Uno R4 Minima [21]; that pin pair is its
author's wiring, not the vendor's statement.

Uses others have made of this:

- A hardware UART on UART1 with a 3.3 V board (Uno R4 Minima) [21].
- An ESP8266 module in place of the Uno [22], and the vendor suggests the same for remote
  measurement [4].
- A USB to UART adapter wired straight to the board, which the vendor requires for firmware
  updates [2] and one Raspberry Pi build uses for normal operation [29].

One author notes that the Uno R3 drives 5 V logic into a 3.3 V board and calls this "out of
specification", saying it works because of series resistors and tolerant pins [20]. That is the
author's claim; this survey found no vendor statement either way.

Whether both UARTs are live at the same time: NOT DETERMINABLE.

### 4.3 Measurement at power-up

The vendor page says a sketch can make the analyzer "automatically perform periodic measurements
immediately after the power is applied", for use in "an antenna tuner" [3]. The sentence
introduces the command list and follows a remark that the Arduino, acting as repeater, can run
any code. Inference: the Arduino does this, not the analyzer firmware. No source shows a firmware mode that measures on its own. Whether firmware 150 emits
RF at power-up before any command arrives: NOT DETERMINABLE. AGENTS.md forbids periodic scans in
any case.

### 4.4 Firmware update path

- Tool: RigExpert FlashTool [2], [9].
- Mechanism in AntScope2: send `BOOTLOADER`, reopen the port at 115200, then exchange framed
  binary blocks with a checksum; the loader identifies itself as "AA-30 ZERO BOOT" [18].
- Vendor instruction: "We strongly recommend updating the analyzer firmware using a USB-to-UART
  adapter. Don't use Arduino." [2]. A Raspberry Pi build repeats the warning and adds "if it
  doesn't recognise your board use older version" [29].
- The schematic shows PROG, BOOT and RST headers that are not fitted [6].
- Search summaries of the RigExpert groups.io list describe an update through an Arduino Uno that
  failed and left a ZERO unusable. The threads could not be opened, so this is unverified [35].

Fit: an update to 2.0 would bring documented single-frequency measurement [2] and probably the
wider frequency limit (section 5, U21). It is a hardware-risk action, it changes the
identification string that the host profile keys on, and AGENTS.md forbids flashing the analyzer.
It is recorded here as information only.

## 5. Uses

Each entry gives what it is, the evidence, what the host tool would need, and how it fits a
manually operated ALE station kiosk. Every measurement below is an RF emission on the connected
antenna or fixture, started by a person, with the transmitter path isolated first.

Maths common to all entries, already in `docs/SPECIFICATION.md`: Z = R + jX,
Gamma = (Z - Z0)/(Z + Z0), SWR, return loss.

### U01. SWR, R and X plots across a band

- Evidence: vendor Processing sketch [3], [17]; AntScope and AntScope2 [3], [12]; many clients
  [20], [21], [23], [24], [26], [27], [28]. Rating: documented.
- Host needs: `fq`, `sw`, `frxN`; n+1 record handling; SWR and return loss from R and X; a plot.
  Sweep sizes in use range from 3 to 1000 points.
- Fit: the basic kiosk view. One sweep per operator request.

### U02. Per-channel SWR check across the ALE channel set

- Evidence: a Python client sends a narrow sweep per 60 m channel (`sw2800`, `frx3`) and prints
  the result per channel [24]; a node.js module returns the lowest-SWR frequency of a sweep [28];
  a user sketch prints only points with SWR under 2.0 [3]. Rating: community-proven as a
  pattern; firmware of those units is not stated.
- Host needs on firmware 150: one narrow sweep per channel with an even n so that a record lands
  on the channel frequency (section 3.3). `fq<channel>`, `sw<small>`, `frx2` is the form already
  run once on this unit (BR-2026-12-07-03). The smallest span firmware 150 accepts is
  NOT DETERMINABLE. On firmware 2.0 the documented form is `sw0`, `frx0` [2].
- Maths: SWR at the channel; optional pass or fail against a limit; optional OSL correction (U04).
- Timing: inference from the single bench run, roughly 0.3 s of exchange per channel
  (`fq`, `sw` and `frx2` together). One run is not a timing specification.
- Fit: the highest-value use for the kiosk. Design point for the coordinator: one operator
  action that runs the whole channel list is a batch of sweeps, and AGENTS.md forbids periodic
  scans and sweep retries. A failed channel should be reported as failed, not re-swept.
- The channel list is private station data. It stays out of Git (`AGENTS.md`).

### U03. Smith chart, parallel equivalent, matching-network values

- Evidence: AntScope2 [18]; Smith chart in a Swift client tested on a ZERO [20]; polar plots and
  series-to-parallel conversion in a Python client [23]; vendor library returns series and
  parallel R and X, phase and reflection magnitude [10]. An AntScope2 fork lists "design a
  matching network" from R and X as a working use [19]. Rating: community-proven.
- Host needs: no new commands. Maths: Gamma plane plot; Rp = (R^2 + X^2)/R and
  Xp = (R^2 + X^2)/X; L-network values from R and X at one frequency (standard circuit theory,
  not taken from a source).
- Fit: useful when adjusting a tuner or matching unit by hand, read off line.

### U04. One-port open, short, load calibration in the host

- Evidence: AntScope2 applies an OSL correction and stores the three standards as Touchstone
  files [18, `calibration.cpp:394`]; a Swift client measured a 50 ohm load at 47.4 to 48.2 ohm
  uncalibrated and 49.2 to 50.0 ohm calibrated on a ZERO [20]; a Python client does the same
  correction [23]; a simpler single-load offset is used in [21]. Rating: community-proven.
- Host needs: three sweeps on an identical frequency grid, one per standard; the standard
  three-term error model; refusal to apply a calibration to a different grid or unit. The
  501-point calibration in [20] took three sweeps with the standards swapped by hand.
- Cautions from that author: do not pull an over-unity corrected reflection back inside the unit
  circle, because that hides a failed sample [20]. This matches the AGENTS.md rule against
  clamping.
- Fit: moves the reference plane to the end of the kiosk's test lead and removes the offset
  shown above. Worth having before any pass or fail limit is trusted.

### U05. Baseline capture and comparison

- Evidence: Touchstone `.s1p` export in [18], [20]; overlay of several stored sweeps and
  before-and-after comparison listed as working uses in [19]; a logger that stores sweeps for
  later replay in AntScope [22]. Rating: community-proven.
- Host needs: store raw records with units, reference impedance and context (already required
  by `AGENTS.md`); export `.s1p`; overlay a stored sweep on a new one.
- Fit: "has this antenna changed since it was last good" is a natural kiosk question, answered
  by a manual sweep against a stored reference. Stored sweeps of real antennas are private
  station data and stay out of Git.

### U06. Cable length and velocity factor from resonances

- Evidence: the AA-30/AA-54 manual: with the far end open, X crosses zero at odd quarter
  wavelengths; with it shorted, at half wavelengths; length follows from the crossing frequency
  and the velocity factor, and the reverse gives velocity factor from a taped length. Its worked
  example recovers a velocity factor within about 1 percent [7]. AntScope2 marks quarter and
  half wave lengths and defaults to a velocity factor of 0.66 [18]. Rating: documented (family).
- Host needs: one sweep of a disconnected cable; zero crossings of X by interpolation; operator
  entry of either length or velocity factor.
- Fit: checks a feedline or a new cable drum without a transmitter. Manual, fixture-only.

### U07. Cable length by fitting two reflections

- Evidence: a Swift client fits a near and a far reflection with a delay and reports a 2.97 m
  cable as 2.962 m on a ZERO; it refuses the result when the fit residual is large, as it is
  for an antenna seen through a line [20]. Rating: community-proven (one author).
- Host needs: one sweep; a least-squares fit over delay; a residual threshold; the alias limit
  set by the frequency step.
- Fit: a refinement of U06. Lower priority.

### U08. Cable loss

- Evidence: the same client reports 0.126 dB/m for RG-174 over 1 to 30 MHz from a shorted
  sample [20]; AntScope2 holds a cable table with loss parameters [18]. Rating: community-proven.
- Host needs: sweep of a cable with the far end open or shorted. Maths (standard line theory,
  inference): one-way loss is half the measured return loss.
- Fit: finds a water-damaged or degraded feedline. Manual, with the antenna end disconnected.

### U09. Cable characteristic impedance

- Evidence: manual method: terminate the cable in a non-inductive resistor of 50 to 100 ohm,
  find the highest and lowest R across a sweep, and take the square root of their product [7].
  Rating: documented (family).
- Host needs: one sweep; maximum and minimum of R; operator confirmation of the termination.
- Fit: occasional bench use.

### U10. Time-domain reflectometry and distance to fault

- Evidence: AntScope2 computes a time-domain view from a frequency sweep: reflection
  coefficient at 50 ohm, a window, a zero-padded inverse transform, a running sum for the step
  response, and an impedance profile [18, `measurements.cpp:3258-3410`]. It requires the sweep
  to start at or below 0.1 MHz and uses 200 to 1000 points over the whole device range
  [18, `measurements.h:28-31`, `mainwindow.cpp:4459-4462`]. A Swift client found a feedline end
  at 1.72 m against 1.747 m known, with a stated resolution of plus or minus 0.47 m, on a ZERO
  [20]. An AntScope2 fork reports distance and open-or-short as reliable and the ohm figure as
  "a rough estimate", and offers a choice of window [19]. Rating: community-proven.
- Host needs: one uniform sweep from the lowest frequency to the highest; rebuild of the
  spectrum down to DC; window; inverse FFT; velocity factor from the operator.
- Limits (inference from the transform, not from a source): two discontinuities closer than
  about c * VF / (2 * span) merge. With a 30 MHz span and a velocity factor of 0.66 that is
  about 3.3 m before the window widens it. The 0.47 m figure in [20] implies a wider span than
  30 MHz, so that unit was used above the original limit (U21). Range without aliasing is about
  c * VF / (2 * step): about 660 m at 200 points over 30 MHz.
- Whether firmware 150 completes a 200-point or larger sweep through the Uno bridge is
  NOT DETERMINABLE (section 7.4).
- Fit: on firmware 150 it can say roughly how far down a long feedline a fault lies, not which
  connector. `docs/SPECIFICATION.md` already defers this pending sampling and velocity-factor
  evidence; this entry supplies the method and its limit.

### U11. Moving the reference plane through a known cable

- Evidence: AntScope2 can add or subtract a cable of stated length, velocity factor and loss
  from a measurement [18, `settings.cpp:897-1055`]. Rating: seen in vendor source.
- Host needs: cable parameters; transmission-line rotation of Gamma with loss.
- Fit: shows antenna impedance at the feed point from a measurement in the shack. Depends on
  U06 and U08 for the cable values. OSL calibration at the far end (U04) is the more direct way.

### U12. Stub cutting and trap tuning

- Evidence: the manual gives stub cutting by watching the X zero crossing while trimming [7].
  Rating for stubs: documented (family). No source shows trap tuning on a ZERO. The method
  (find the impedance peak of the parallel circuit) follows from U13. Rating for traps:
  speculative.
- Host needs: repeated operator-started narrow sweeps; a readout of the crossing frequency.
- Fit: occasional antenna-building aid.

### U13. Inductors, capacitors, ferrite chokes

- Evidence: the manual gives capacitors from "a few pF to about 0.1 uF" and inductors from
  "a few nH to about 100 uH", measured at a frequency where the reactance is 25 to 100 ohm,
  with short leads [7]. A Python client plots the impedance of a ferrite bead across frequency
  on a ZERO and converts to inductance, capacitance and parallel form [23]. A magazine review
  lists component testing [14]. Rating: documented (family) and community-proven.
- Host needs: one sweep or a single point; L = X / (2 pi f), C = -1 / (2 pi f X); a choice of
  frequency by the reactance window above; optional averaging (three readings and a short
  moving window are used in [23]).
- Fit: checks a common-mode choke or a matching component on the bench. Choke impedance in the
  thousands of ohms sits near the top of the published R and X range [5], so accuracy there is
  NOT DETERMINABLE.

### U14. RF transformers and baluns

- Evidence: manual method: put a 50 ohm resistor on the secondary and read SWR, R and X on the
  primary across frequency [7]. Rating: documented (family).
- Host needs: an ordinary sweep.
- Fit: checks a balun or unun before it goes up a mast.

### U15. Crystals and filters

- No source shows this on a ZERO. Rating: speculative.
- What it would need: a very narrow sweep around series resonance with fine steps (the entry
  resolution is 1 Hz [5]); the frequency and resistance at minimum impedance; the parallel
  resonance; motional values from the two. A filter can only be seen as an input impedance,
  because the instrument has one port.
- Hazard: the port delivers a +13 dBm square wave [5], about 20 mW into a matched load
  (arithmetic). Crystal makers specify a maximum drive level, "usually specified in microwatts or
  milliwatts", and warn of "premature aging or damage" above it [16]. A series resistor or
  attenuator would be needed (inference).
- Fit: none for the kiosk. Listed for completeness.

### U16. RF signal source

- Evidence: the handheld manual has an "RF signal generator" use at +13 dBm with a rectangular
  waveform [7]; the vendor pitch and a review call the ZERO a frequency generator [4], [14].
  The review says the output "can be set to a fixed frequency" without saying how [14].
  Rating: documented (family) for the handheld.
- For the ZERO no command produces a steady carrier. `ON` is a candidate (section 3.1). The only
  certain way to make it emit is a sweep, which lasts milliseconds per point. Whether the output
  stays on after a sweep is NOT DETERMINABLE (BR-2026-12-07-03 records the RF state as unknown).
- Fit: poor, and it cuts against the station rules. A receiver check tone from the analyzer
  would be an intentional emission on an antenna. Not recommended.

### U17. Tuner, auto-tuner and magnetic-loop control

- Evidence: the vendor suggests it: "Want to make your own automatic antenna tuner? Use .ZERO!"
  [4], [3]. One repository states the aim of adding the board to a magnetic-loop controller and
  contains no working code [31]. A keypad analyzer project lists a tuning wizard as planned [30].
  No working closed loop was found. Rating: speculative.
- What it would need: single-frequency measurements in a loop, a search over tuner settings, and
  a relay that keeps the analyzer away from the transmitter.
- Fit: not permitted as a loop. AGENTS.md forbids automatic tuning and switching, and the
  analyzer must never see transmitter power. What does fit: a manual per-channel measurement
  (U02) with U03 maths, giving an operator the load impedance to set a tuner preset by hand.

### U18. Live readout while adjusting an antenna

- Evidence: AntScope2 has a continuous scan [18]; its fork lists single-frequency live readout
  and a large SWR display as working uses [19]; standalone builds show a live SWR [21], [25],
  [26]. Rating: community-proven.
- Host needs: repeated sweeps until the operator stops them.
- Fit: this is a repeating emission and collides with the no-periodic-scan rule unless Alex
  rules that an attended, operator-held repeat is a different thing. Flagged for decision, not
  recommended by default.

### U19. Remote loggers, standalone analyzers, unattended monitoring

- Evidence: ESP8266 logger with stored sweeps [22]; Arduino standalone analyzers with displays
  [11], [21], [25], [26], [30]; Raspberry Pi with a touch screen running AntScope2 [12], [29].
  Rating: community-proven.
- Unattended antenna monitoring: no source shows it, and the manual warns against it: "Never
  leave the analyzer connected to your antenna after you finished operating it" [7].
  Rating: speculative, and against AGENTS.md.
- Fit: the kiosk already is the remote display. Nothing to adopt.

### U20. Running AntScope2 or a fork against the same port

- Evidence: the vendor says the ZERO works with AntScope and AntScope2 through the repeater [3]
  and published Linux build steps [12]. A maintained fork adds a TDR tool, window choice,
  segmented sweeps and a loopback control interface [19]. Rating: documented.
- What it sends that our tool does not: `ping`, `off`, possibly `EFRX` or `FDB`, and
  `BOOTLOADER` from its firmware-update menu [18].
- Fit: useful as an independent cross-check of our maths on stored `.s1p` files, with no
  hardware attached. Pointing it at the live port means commands outside our tested set reach
  the analyzer. Not recommended without a bench ruling.

### U21. Use above 30 MHz

- Evidence: a QRZ forum thread started by UT2UM says that with AntScope the board "works up to 230 Megahertz"
  after a configuration change, that AntScope2 allows 170 MHz, and that "artifacts are formed on
  the graph at frequencies of about 112 and 150 MHz" [13]. The vendor blog repeats 100 kHz to
  170 MHz [11]. A community author says recent firmware removed the limit and that results at
  70 cm "weren't believable" [26]. The Si5351A is specified to 200 MHz [15].
  Rating: community-proven on later firmware.
- On firmware 150: NOT DETERMINABLE. AntScope2 limits the "AA-30 ZERO" identity to 30 MHz [18].
- Accuracy above 30 MHz is outside the published specification [5].
- Fit: none for HF ALE channels. It would matter only for TDR resolution (U10).

## 6. What the host tool would need, in one table

| Need | Serves | Status in this repo |
|---|---|---|
| Even-n narrow sweep centred on a stated frequency | U02 | Form run once at the bench (B03) |
| Refusal list for dangerous and untested strings | all | New; section 3.5 |
| Record count check against n+1, with a short sweep kept as incomplete | all | Required by AA-11 to AA-13 |
| Per-reply and whole-sweep timeouts, no automatic retry | all | Required by AA-13, AA-19 |
| Discard of stale bytes before a request; tolerance of noise before the `ver` reply | all | Suggested by [20], [27] |
| Rejection of `nan`, non-finite and out-of-range values without clamping | all | Required by `AGENTS.md` |
| OSL calibration store keyed to unit, firmware and grid | U02 to U05, U10 | New |
| Touchstone `.s1p` export and import | U04, U05, U20 | New (CSV and JSON export exist as AA-17) |
| Stored-sweep overlay | U05 | New |
| X zero-crossing finder | U06, U12 | New |
| Windowed inverse FFT with DC rebuild | U10 | New; deferred in `docs/SPECIFICATION.md` |
| Smith chart and series-to-parallel conversion | U03 | New |

All of the maths can be built and tested against synthetic fixtures inside M1 without touching
hardware.

## 7. Hazards and limits

### 7.1 RF into the analyzer

- "Never inject RF signal or DC voltage into the antenna connector of the analyzer. Do not
  connect it to your antenna if you have active transmitters nearby." [7]
- "Never leave the analyzer connected to your antenna after you finished operating it.
  Occasional lightning strikes or nearby transmitters may permanently damage it." [7]
- "Avoid static discharge while connecting a cable"; ground the cable first [7].
- Connect the cable to the analyzer before connecting the analyzer to the computer [7].
- No maximum input power is published for the ZERO [5]. The schematic text shows no part
  identified as RF-port protection (inference from the parts list only) [6].
- Inference for this station: an ALE station transmits on its own schedule when it sounds. An
  antenna near the transmitting one picks up that signal, and the analyzer on it would receive
  it. The manual's "active transmitters nearby" warning therefore applies to the station's own
  transmitter as well as to the analyzer's own feed. Isolation has to come from hardware and
  procedure, as `AGENTS.md` already says.

### 7.2 RF out of the analyzer

- The output is a square wave at +13 dBm [5]. A square wave carries odd harmonics (inference),
  and a sweep radiates on every frequency it steps through when an antenna is connected.
- "Do not leave the analyzer in active measurement mode when you are not actually using it. This
  may cause interference to nearby receivers." [7]
- The RF state after a sweep, after `OFF`, after a serial disconnect and at power-up is unknown
  on this unit (section 9).

### 7.3 Firmware and bootloader

- Updating through an Arduino is against the vendor's instruction [2], and one unverified
  community report describes a board left unusable [35].
- `BOOTLOADER` is a plain text command on the same port as measurements [18]. A typing error or
  a third-party program can send it.
- Unverified search summaries also mention a ZERO that failed from a shorted capacitor on its
  3.3 V rail [35].

### 7.4 Sweep size and data integrity

- Reports of the largest workable sweep disagree: a logger uses `frx1000` [22]; one author on
  firmware 2.0 reports "Practical max" about 700 and a stall at `frx800` [21]; a fork provides a
  setting to split large sweeps into several [19]. AntScope2 gives no sweep limit: its points
  box allows up to 999999 [18, `mainwindow.ui:455`], and its 1000 is the cap on the TDR sweep
  only (`TDR_MAXPOINTS`, U10).
  The limit on firmware 150 through a 38400 software UART is NOT DETERMINABLE.
- The stock repeater has no buffering beyond the Arduino library's own. One author wrote a
  buffered replacement for that reason [20]. Flashing the bridge is outside this survey.
- A zero-span sweep request hung a different RigExpert model [19]. `sw0` on firmware 150 is
  untested and should stay refused (section 3.5 and ND-04).
- Bogus records occur: [20] counts samples "the analyzer failed to measure"; [21] guards against
  non-finite and implausible values; the vendor documents `nan` [1].

### 7.5 Accuracy

- Uncalibrated, one unit read a 50 ohm load as 47.4 to 48.2 ohm, SWR 1.04 to 1.06; repeat sweeps
  agreed to about 1 percent in reflection magnitude [20]. No vendor accuracy figure was found on
  the ZERO pages read [5].
- This unit's single bench sweep read about 58.8 ohm into the load the owner reports as a dummy
  load (BR-2026-12-07-03). Whether that offset belongs to the analyzer, the lead or the load is
  NOT DETERMINABLE from one uncalibrated sweep (ND-14).
- Published reading limits are SWR 100, R 10000 ohm and X plus or minus 10000 ohm [5].
- Above 30 MHz, artefacts near 112 and 150 MHz are reported [13].
- The TDR impedance figure is approximate even in the vendor's own algorithm, by one
  maintainer's test [19].

## 8. Conflicts between sources

| Point | Position A | Position B | Stronger evidence for this unit |
|---|---|---|---|
| Records per `frxN` | n+1 [1], [2], [20] | n ("frx3 returns 3 lines") [3] | Bench record: n+1 |
| Line ending | CR or LF "but not both" [1] | CR LF in ZERO examples [3] | Bench record: CR LF works |
| `ON` needed before a sweep | Yes on firmware 2.0 [21] | Not sent by vendor ZERO code [17], [25] | Bench record: data without `ON` |
| Single-frequency sweep | Added in 2.0 [2] | `SW0` in the 2017 vendor sketch [17] | Neither. ND-04 |
| Largest sweep | 1000 [22] | about 700 [21] | Neither. ND-05 |
| AntScope2 licence | GPL version 3 text in `LICENSE.txt` [18] | "MIT-licensed" per [20] and an MIT notice quoted there | The file in the repository at the cited commit |

## 9. NOT DETERMINABLE register

Each entry says what would answer it. None of these is a request to run anything.

| ID | Question | What would answer it |
|---|---|---|
| ND-01 | Does firmware 150 accept `OFF` and `ON`, and what does it reply? | An approved single-command bench exchange for each. *Update 2026-12-07:* answered for `OFF` only. `off` after a completed `frx2` got `OK` on 150 (`docs/BENCH_RECORD.md`, BR-2026-12-07-04), from one observation. RF-off is still not independently verified (ND-02). `ON` is still open. |
| ND-02 | Is RF present at the port after a sweep completes, after `OFF`, after the port closes, and at power-up? | An approved bench test with an independent RF observer on a dummy load (the waived B04). |
| ND-03 | Does a byte sent during a sweep abort it on firmware 150? | An approved bench test on a dummy load, with the same RF observer. |
| ND-04 | Does firmware 150 accept `sw0` and `frx0`, and what is the smallest span it accepts? | An approved bench exchange on a dummy load, or vendor release notes for 1.5 to 2.0. |
| ND-05 | What is the largest n that completes through the Uno bridge on firmware 150? | An approved stepped test on a dummy load. |
| ND-06 | Which of `GET`, `GTn`, `DEx`, `EFRX`, `FDB`, `ping`, `FLASHR` does the ZERO implement, and what do `EFRX` and `FDB` mean? | Vendor confirmation; or an approved single-command test for each that Alex judges safe. |
| ND-07 | What changed in firmware 1.6, 1.7, 1.8 and 1.9? | Vendor release notes; none were found. |
| ND-08 | Is 150 firmware 1.5? | Vendor confirmation. Current basis is inference from [8] and [18]. |
| ND-09 | Does firmware 150 measure above 30 MHz? | An approved bench exchange on a dummy load. |
| ND-10 | What does each of the four LEDs indicate? | Vendor documentation; or observation during an approved sweep. |
| ND-11 | Are both UARTs active at once, and does the firmware emit anything unprompted at power-up? | Vendor documentation; or a passive listen on an approved bench set-up. |
| ND-12 | What input level damages the port? | A vendor rating. None is published. Not a thing to find by test. |
| ND-13 | What do the groups.io threads on failed updates and a failed board actually say? | A member reading the threads at [35]. |
| ND-14 | What is the accuracy of this unit at high impedance and at the band edges? | Approved measurements of known standards after OSL calibration. |

## 10. Candidate order of value for the kiosk

This is a suggestion for the coordinator, not a plan.

1. Refusal list for dangerous strings (section 3.5). Needs no hardware and removes the worst
   failure.
2. Per-channel SWR check with an even-n narrow sweep (U02).
3. Host-side OSL calibration (U04) and stored baselines (U05).
4. Cable length, velocity factor and loss (U06, U08), then TDR (U10).
5. Smith chart and matching values (U03).
6. Resolve ND-01 to ND-03, because every other use rests on knowing when the port is quiet.

## References

[1] RigExpert, "Data exchange with RigExpert antenna analyzers," web page. Archived 10 Nov. 2023.
[Online]. Available: https://web.archive.org/web/20231110102732/https://old.rigexpert.com/data-exchange-with-rigexpert-antenna-analyzers/ (accessed 7 Dec. 2026).

[2] A. Antonov, "New firmware for AA-30 ZERO," RigExpert blog, 5 Feb. 2020. Archived 7 Feb. 2026.
[Online]. Available: https://web.archive.org/web/20260207170909/https://old.rigexpert.com/new-firmware-for-aa-30-zero/ (accessed 7 Dec. 2026).

[3] RigExpert, "Getting started with the ZERO," product page. Archived 16 Jul. 2026. [Online].
Available: https://web.archive.org/web/20260716105137/https://old.rigexpert.com/products/antenna-analyzers/aa-30-zero/getting-started-with-the-zero/ (accessed 7 Dec. 2026).

[4] RigExpert, "Meet the AA-30.ZERO," news item, 5 Oct. 2017. Archived 22 Aug. 2025. [Online].
Available: https://web.archive.org/web/20250822083852/https://old.rigexpert.com/news/meet-the-aa-30-zero-rigexpert-cheapest-antenna-analyzer/ (accessed 7 Dec. 2026).

[5] RigExpert, "AA-30.ZERO specifications," product page. Archived 22 Aug. 2025. [Online].
Available: https://web.archive.org/web/20250822222953/https://old.rigexpert.com/products/antenna-analyzers/aa-30-zero/specifications-zero/ (accessed 7 Dec. 2026).

[6] RigExpert, "AA-30 ZERO schematics and drawings," schematic. Archived 24 Mar. 2022. [Online].
Available: https://web.archive.org/web/20220324193931/https://www.rigexpert.com/files/manuals/aa30zero/AA-30_ZERO_schematics_and_drawings.pdf (accessed 7 Dec. 2026).

[7] Rig Expert Ukraine Ltd., "AA-30 / AA-54 Antenna Analyzer User's manual," 12 Jun. 2014.
Archived 4 Dec. 2024. [Online]. Available: https://web.archive.org/web/20241204022659/https://rigexpert.com/files/product_documentation/aa3054/aa-30-54-manual.pdf (accessed 7 Dec. 2026).

[8] RigExpert, "Index of /files/firmware/aa30zero/rev_1," file listing. Archived 12 Nov. 2020.
[Online]. Available: https://web.archive.org/web/20201112032248/https://rigexpert.com/files/firmware/aa30zero/rev_1/ (accessed 7 Dec. 2026).

[9] RigExpert, "Index of /files/software/FlashTool," file listing. Archived 11 Jul. 2026.
[Online]. Available: https://web.archive.org/web/20260711181713/https://rigexpert.com/files/software/FlashTool/ (accessed 7 Dec. 2026).

[10] RigExpert, "RigExpertZero library for Arduino," blog, 12 Feb. 2020. Archived 16 Jun. 2026.
[Online]. Available: https://web.archive.org/web/20260616060539/https://old.rigexpert.com/rigexpertzero-library-for-arduino/ (accessed 7 Dec. 2026).

[11] RigExpert, "Arduino + AA-30.ZERO = tiny analyzer," blog, 17 Feb. 2020. Archived 16 Jun. 2026.
[Online]. Available: https://web.archive.org/web/20260616055905/https://old.rigexpert.com/arduino-aa-30-zero-tiny-analyzer/ (accessed 7 Dec. 2026).

[12] RigExpert, "AntScope2 for Rasberry Pi (Raspbian)," blog, 4 Dec. 2019. Archived 7 Jun. 2026.
[Online]. Available: https://web.archive.org/web/20260607075347/https://old.rigexpert.com/antscope2-for-rasberry-pi-raspbian/ (accessed 7 Dec. 2026).

[13] UT2UM, "A little more about the AA-30 ZERO from RigExpert," QRZ Forums, thread 691567,
8 Feb. 2020. Archived 26 Oct. 2021. [Online]. Available: https://web.archive.org/web/20211026174911/https://forums.qrz.com/index.php?threads/a-little-more-about-the-aa-30-zero-from-rigexpert.691567/ (accessed 7 Dec. 2026).

[14] "In Depth: RigExpert AA-30 Zero," DIYODE Magazine, no. 12, Jun. 2018. Archived 31 Mar. 2023.
[Online]. Available: https://web.archive.org/web/20230331004225/https://diyodemag.com/reviews/new_and_reviewed_in_depth_rigexpert_aa-30_zero (accessed 7 Dec. 2026).

[15] Silicon Laboratories, "Si5351A/B/C-B I2C-Programmable Any-Frequency CMOS Clock Generator +
VCXO," datasheet, Rev. 1.3, Mar. 2020. [Online]. Available: https://cdn.sparkfun.com/assets/3/e/a/9/a/Si5351-datasheet.pdf (accessed 7 Dec. 2026).

[16] Renesas Electronics, "Quartz Crystal Drive Level," Application Note AN-830. [Online].
Available: https://www.renesas.com/en/document/apn/830-quartz-crystal-drive-level (accessed 7 Dec. 2026).

[17] RigExpertDev, AA-30.ZERO, commit e3ae122. Licence: none stated.
https://github.com/RigExpertDev/AA-30.ZERO

[18] Rig Expert Ukraine Ltd., AntScope2, commit 72f6bab. Licence: GNU GPL version 3 (text of
`LICENSE.txt` at that commit). https://github.com/rigexpert/AntScope2

[19] K4HEZ, AntScopeZ, commit 771100f. Licence: MIT for its own source files, GNU GPL version 3
or later for the combined program (per its `LICENSE.txt`). https://github.com/K4HEZ/AntScopeZ

[20] A. Pede, rigexpert-swift, commit e1e4f28. Licence: MIT.
https://github.com/andreapede/rigexpert-swift

[21] gflerm, SWR-Meter, commit 0654625. Licence: MIT. https://github.com/gflerm/SWR-Meter

[22] jazzkutya, aa30zero-wifi, commit c2ed77c. Licence: MIT.
https://github.com/jazzkutya/aa30zero-wifi

[23] zzzzhuzhuo, pyvna, commit 991e1b4. Licence: none stated. https://github.com/zzzzhuzhuo/pyvna

[24] E. Kinnee, AA-30-ZERO, commit 0cf992c. Licence: GNU GPL version 2.
https://github.com/ekinnee/AA-30-ZERO

[25] UR4MCB, tiny_analyzer, commit e35f0e6. Licence: MIT; bundles the RigExpertZero library,
marked by RigExpert Ltd. as released into the public domain. https://github.com/UR4MCB/tiny_analyzer

[26] VK3EET, analyzer-1, commit a24ff32. Licence: none stated. https://github.com/VK3EET/analyzer-1

[27] spinor1, aa30zero, commit e43ca98. Licence: none stated. https://github.com/spinor1/aa30zero

[28] echicken, AA-30.ZERO, commit f5df7b3. Licence: MIT. https://github.com/echicken/AA-30.ZERO

[29] normanruta, AA-30.zero-raspberry.zero, commit e84d5b6. Licence: none stated.
https://github.com/normanruta/AA-30.zero-raspberry.zero

[30] TemporarilyOffline, AA-30.Zero, commit 0c6615b. Licence: none stated.
https://github.com/TemporarilyOffline/AA-30.Zero

[31] ad7tv, auto-tuner-aa-30, commit 7ee8cb4. Licence: none stated.
https://github.com/ad7tv/auto-tuner-aa-30

[32] loxodes, rigexpert_python, commit e5b9cdd. Licence: MIT.
https://github.com/loxodes/rigexpert_python

[33] I. A. Sergeev, rigexpert-tool, commit bf1cc3d. Licence: MIT.
https://github.com/vsergeev/rigexpert-tool

[34] ciric50, rigexpert, commit 78ccb54. Licence: GNU GPL version 3.
https://github.com/ciric50/rigexpert

[35] RigExpert-Family group, groups.io, topics "AA-30 Zero firmware update" (77356198),
"AA-30 Zero problem" (92049459), "Problem with firmware update" (95367041). Not read in primary
form: the site refused automated access and no archive copy exists. Content known only from
search-engine summaries. https://groups.io/g/RigExpert-Family

[36] RigExpert, "RigExpert AA-30 ZERO," discontinued-products page. Archived 7 Jun. 2026.
[Online]. Available: https://web.archive.org/web/20260607084138/https://rigexpert.com/discontinued-products/rigexpert-aa-30-zero/ (accessed 7 Dec. 2026).
