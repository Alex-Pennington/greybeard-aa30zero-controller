# B03/B04 RF plan — draft for review, not an authorisation

Status: DRAFT. Alex ruled for B03/B04, 2026-12-07: "Hold; plan it after B02". B02 passed on 2026-12-07
(BENCH_RECORD BR-2026-12-07-02, reply `AA-30 ZERO 150`). This plan needs a separate agent's
adversarial review and then Alex's RF approval. Until both exist, no `fq`, `sw` or `frx` is sent.

**Status update 2026-12-07.** The DRAFT status line above is superseded:
- **B03: PASS.** One sweep went into the dummy load (BENCH_RECORD BR-2026-12-07-03).
- **B04: WAIVED BY OWNER, not passed.** No independent RF-off evidence was taken (BR-2026-12-07-03).
- **B04-off: PASS** for its objective, under Alex's Ruling B. `off` after a completed `frx2` got
  `OK` on firmware 150 (BR-2026-12-07-04). This shows the command was accepted. RF-off is still not
  independently verified.

## 1. RF-off method

**No stop command is documented.** The manufacturer's table lists `ver`, `fq`, `sw` and `frx`
only [2]; NATIVE_PROTOCOL.md:12. No stop command is guessed (AGENTS.md:5).

**RF source.** The schematic BOM lists U2 Si5351A "I2C-programmable any-frequency CMOS clock
generator", U5 74AC04SC hex inverter and U6 ADG779 SPDT switch, with test points TP2 "RF1",
TP3 "RF2" and TP10 "RF_SW" [3, BOM items 124-138]. Whether the firmware disables the Si5351
outputs after a sweep is NOT DETERMINABLE: the firmware source is not published.

**How the analyzer is powered here (inference).** The stock arrangement plugs the board onto
the Uno headers [2] ("simply plug your AA-30.ZERO into your Arduino board"), and the analyzer
runs at 5 V [2] (HARDWARE.md:11). Inference: the analyzer takes 5 V from the Uno's 5 V rail,
which is fed from USB unless a supply is on the Uno barrel jack or VIN. Not observed by the
agent, so it is an attestation item (§3).

**What actually stops RF.** Removing the analyzer's 5 V supply. With no other supply attached,
that means unplugging the Uno's USB cable. A serial close or USB disconnect is not proof of RF
off (AGENTS.md:5). The Uno reset on port open does not reset or unpower the analyzer, which
stays on the 5 V rail (inference).

**Software power-off from Saga: NOT DETERMINABLE, and not to be relied on.**
- The Uno is on Intel xHCI root hub bus 1, port 10 (`lsusb -t`; `usb1-port10/location=0x8000000a`).
- The port's `disable` attribute switches Vbus "only on hubs that support power switching --
  most hubs don't support it" [4, lines 239-246].
- The hub descriptor needs root to read (`lsusb -v -s 1:1` printed nothing), and `uhubctl` is
  not installed. Whether this root port physically switches Vbus is therefore unknown.
- Every connected port reports `over_current_count=4` (usb1-port4, usb1-port10, usb2-port3,
  usb2-port4). The cause is NOT DETERMINABLE, and the kernel journal holds no over-current line.
- **Method for B03/B04: a human unplugs the USB cable at the Uno.**

**FRX completion.**
- [2] shows `FRX10` after `SW1000000` returning 11 rows, from 14.000000 to 15.000000
  (N+1 inclusive), with no line shown after the last row.
- RigExpert's Processing sketch sends the next `FQ` only on receiving "OK"
  (`AA_30_ZERO_SURFACE.pde:214-224`), keeps `maxSamples + 1` points per set (`:78`, `:231`), and
  shifts older sweep sets (`:227-236`). Inference only: the analyzer may send "OK" after the last
  FRX row. This is unverified.
- **Whether RF stops after the last point is NOT DETERMINABLE from RigExpert sources.** B04
  must observe it independently.

## 2. Independent RF-off evidence (B04)

**Nothing on Saga can observe RF.** `lsusb` on 2026-12-07 shows only:
- root hubs 1d6b:0002 and 1d6b:0003;
- the Uno, 2341:0043;
- a WD My Book, 1058:25ee;
- a SanDisk Cruzer, 0781:5597.

There is no SDR, receiver or spectrum analyser.

**Candidate instruments, owner-supplied and not on Saga today:**
- a general-coverage receiver or SDR tuned to the stimulus, with its antenna near the dummy
  load and no galvanic connection to the SMA;
- an oscilloscope probe on TP2/TP10 [3].

Probing a test point means touching the board, so it needs its own approval. Analyzer LEDs
D1-D6 are not documented as an RF indicator, so they do not count as evidence.

**If no independent instrument is present, B04 is BLOCKED.** B03 may still run if Alex approves,
treating RF as ON from `frx` until the USB cable is unplugged.

## 3. First sweep (B03, used for the B04 observation as well)

**Stimulus:** `fq14500000`, `sw1000000`, `frx2`.
- Centre 14.5 MHz, span 1 MHz, endpoints 14.0 and 15.0 MHz, within 60 kHz-30 MHz.
- These are the manufacturer's example frequencies [2], so its 11-row FRX10 example is the
  reference. Commands are lowercase, as `ver` was accepted in lowercase (BENCH_RECORD).
- **N profile:** 2 records. **N+1 profile:** 3 records, 14.000000, 14.500000 and 15.000000.
  - The manufacturer's example predicts N+1.
  - Any other count is COUNT_MISMATCH.
  - Neither profile is promoted to verified until the result is recorded and reviewed.
- Output is about +13 dBm, roughly 20 mW, into 50 ohms (HARDWARE.md:10), into the dummy load
  only. Frequency choice and emissions are Alex's to approve.

**Attestations Alex makes at the bench, recorded verbatim in BENCH_RECORD before the run:**
1. "A 50-ohm dummy load is on the analyzer SMA."
2. "Nothing else is connected to the SMA: no adapter tee, coax run, antenna, tuner, radio or
   transmitter path."
3. "The analyzer is powered only from the Uno, which is powered only by Saga's USB cable. Nothing
   is on the barrel jack or VIN."
4. "I am at the bench and can unplug the Uno's USB cable at once."
5. "The independent RF observer is running: [instrument, frequency]", or "No independent
   observer is present; B04 is BLOCKED."

## 4. Abort and stop rules, and records

**Before `frx`.** Abort and send nothing further if any of these occurs:
- any of the four pre-open gates fails;
- the `ver` reply is not `AA-30 ZERO 150`;
- `fq` or `sw` gets no `OK` within its deadline;
- an unexpected byte arrives.

`frx` is sent only after both `OK`s.

**After `frx`.**
- Never send another byte: no stop command, no retry, no second sweep.
- Read until the expected count plus a 3 s quiet period, or until the hard deadline.
- On a malformed record, over-count, timeout or abnormal bench observation (heat, smell, load
  warm), close the port and unplug the USB.
- RF is treated as ON until the independent observer shows it absent, or the USB is unplugged.
  The completion line, a timeout or a closed port does not prove RF off (SPECIFICATION AA-14).

**Stop the gate on:** unexpected RF, any other SMA connection, wrong voltage or abnormal
behaviour (BENCH_RECORD.md:3).

**Recorded:**
- the raw byte log with monotonic timestamps, in `bench/private/` only;
- the observer's timeline: RF absent before `frx`, present during, then the state after the last
  row and after the unplug, with times;
- the attestations, approval, record count against the profile, and the presence of any `OK`
  after FRX.

A redacted summary goes in BENCH_RECORD. No station data.

## 5. Tool change (describe only; not written)

A new `host/bench_b03_sweep.py`. `bench_b02_ver.py` stays unchanged.

**Approval token.**
- It refuses to run unless `bench/private/approvals/B03.json` exists and matches the built-in
  stimulus exactly: gate, `fq`, `sw`, `frx`, approver, date, and the commit of this plan.
- The token is single-use: the tool renames it to `B03.json.used` before opening the port, so a
  second run is impossible without a new token.

**Session.**
1. Run the four pre-open gates.
2. Open once at 38400 8N1 and stay silent for 3 s.
3. Send `ver` and require `AA-30 ZERO 150`. `ver` is an extra byte beyond fq/sw/frx and is
   listed for the reviewer.
4. Send `fq14500000\r\n` and require `OK`, within a 2 s deadline.
5. Send `sw1000000\r\n` and require `OK`, within a 2 s deadline.
6. Send `frx2\r\n` exactly once.

**Reading and parsing.**
- Strict CSV parse, three finite fields, at most 256 bytes per line.
- Monotonic frequencies must fall within 14.0-15.0 MHz.
- Accept 2 or 3 records and label the profile observed.
- Inter-record deadline 5 s, hard deadline 20 s from `frx`. These are tool limits, not device
  facts.
- Then read for a 3 s quiet period, log, close and print "UNPLUG USB NOW: RF state unknown".

**Hard limits.** No loop or retry anywhere. Constant command bytes only; no user-supplied
frequencies. Logs go to `bench/private/` only.

## References

[1] RigExpert, "AA-30.ZERO", GitHub RigExpertDev/AA-30.ZERO, commit e3ae122, no licence declared. https://github.com/RigExpertDev/AA-30.ZERO

[2] RigExpert, "Getting started with the ZERO", web page. https://old.rigexpert.com/products/antenna-analyzers/aa-30-zero/getting-started-with-the-zero/ (Wayback Machine snapshot 20260716105137)

[3] RigExpert, AA-30.ZERO schematic and BOM, 6 pages (local copy, msc-handoff `manuals/rigexpert_aa-30-zero_schematic.pdf`, not redistributed).

[4] Linux kernel, `Documentation/ABI/testing/sysfs-bus-usb`, v6.8, GPL-2.0. https://github.com/torvalds/linux/blob/v6.8/Documentation/ABI/testing/sysfs-bus-usb
