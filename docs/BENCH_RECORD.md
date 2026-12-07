# Blank bench record — not an authorization

Record ID/date/operator/reviewer; gate and explicitly approved scope; redacted device/Uno versions and existing bridge evidence; host OS and USB settings; supply and wiring; isolated fixture and independent transmitter isolation; known passive loads/instruments/calibration/uncertainty; reference plane/adapters; approved stimulus and limits; raw command/response trace (no station data); count/completion/RF-off evidence; measured impedance/error/repeatability; result PASS/FAIL/BLOCKED/NOT RUN; deviations, corrective action, next approved gate. Keep real records private. Stop on unexpected RF, unsafe route, lost inhibit, incorrect voltage, abnormal behavior or invalid observations. No test involving transmitter power at analyzer input.

## BR-2026-12-07-01 — B01 inventory, B02 identification

- **Approval:** Alex, 2026-12-07, question dialog, relayed by the coordinator. Scope B01 and B02 only. No RF; no `fq`, `sw` or `frx`. B03 and B04 held.
- **Independent safety review (AGENTS.md:6):** none named in the approval. The B02 session was not run, so this question was never reached. *Superseded 2026-12-07:* the coordinator ruled that the B01/B02 plan went through a separate agent's adversarial review before Alex approved it. That covers AGENTS.md:6 for this non-RF step only, and the RF gates stay held.
- **Operator:** coding agent, read-only host inspection. **Reviewer:** none.
- **Host:** Saga, Ubuntu 24.04.5 LTS, kernel 6.8.0-147-generic. pyserial 3.5 (distro) installed, not used.
- **Fixture (owner report, not observed by the agent):** a dummy load is on the analyzer SMA, and there is no transmitter path.

### B01 — read-only inventory: BLOCKED

Sources were sysfs, `udevadm info` and `/dev/serial` listings. The tty was never opened.

| Item | Observed |
|---|---|
| Node | `/dev/ttyACM0`, `root:dialout 0660`, the only `ttyACM*`/`ttyUSB*` present |
| sysfs | `/sys/devices/pci0000:00/0000:00:14.0/usb1/1-10/1-10:1.0` |
| VID:PID | `2341:0043` (udev hwdb: "Arduino SA", "Uno R3 (CDC ACM)") |
| bcdDevice / speed / power | `0001` / 12 Mbit/s / 100 mA |
| Manufacturer string | `Arduino (www.arduino.cc)` |
| Product string | empty in sysfs; udev `ID_MODEL=0043` |
| Driver | `cdc_acm` |
| by-id | `/dev/serial/by-id/usb-Arduino__www.arduino.cc__0043_<SERIAL-REDACTED>-if00` |
| USB serial number | redacted |
| `ID_MM_DEVICE_IGNORE` | **absent** on the tty, the USB interface (`1-10:1.0`) and the USB device (`1-10`) |
| `ID_MM_CANDIDATE` | `1` on the tty |
| ModemManager | `active`. `mmcli -L`: "No modems were found". Journal 08:46:36: `couldn't check support for device '.../usb1/1-10': not supported by any plugin` |
| Other openers | `fuser /dev/ttyACM0` reported none (rc 1) |

`/etc/udev/rules.d/70-snap.snapd.rules:690` reads `ATTRS{idVendor}=="2341", ENV{ID_MM_DEVICE_IGNORE}="1"`, inside a block gated at lines 607-609 to `SUBSYSTEM=="usb"`, `DEVTYPE=="usb_device"`. The property is nonetheless absent on every node of this device. Why the rule did not take effect is NOT DETERMINABLE from a read-only inspection. Whether ModemManager opened the port or sent probe bytes before rejecting it is also NOT DETERMINABLE: the journal at its default level holds only the single line above.

Firmware was not read back, and nothing was flashed or modified. Saga's udev and ModemManager configuration were left unchanged.

**Result: BLOCKED.** The brief's stop condition is met: the ModemManager ignore property is absent. **Deviation:** none. **Corrective action:** a decision on ModemManager exclusion for this device. The change is outside this worker's scope.

**Gate revision, 2026-12-07, coordinator ruling (Saga config not changed).** The original stop condition (property absent) was replaced by four checks run immediately before the open, on this evidence:

- ModemManager rejected the device at 08:46:36 ("not supported by any plugin").
- The kernel log shows a single enumeration of `usb 1-10`, at 08:46:32.
- `fuser` shows no holder.

Whether ModemManager sent probe bytes to the port between 08:46:32 and 08:46:36 is NOT DETERMINABLE. Inference: AT probe bytes are not the documented RF command. Of the native commands, only `frx` is classed as active RF (NATIVE_PROTOCOL.md:10, `frx<N>` "ACTIVE RF sweep"). The analyzer's response to arbitrary bytes is not documented.

**Revised result: PASS with deviation.** The inventory is complete. The deviation is that `ID_MM_DEVICE_IGNORE` is absent, and the absence was accepted by the coordinator's gate revision. The original BLOCKED result above stands for the original stop condition.

### B02 — single `ver` session: NOT RUN

The session was held because B01 is blocked. No port was opened, and no bytes were sent or received. Reset behaviour was not observed. The host baud for the run would have been 38400 8N1 (see DECISIONS.md D02).

*Superseded the same day by the run below, after the gate revision.*

### B02 — single `ver` session, run 2026-12-07: FAIL (no identification)

**Pre-open gates.** All four were checked in the same shell invocation as the run, immediately before it:

1. One candidate, `2341:0043`.
2. `fuser /dev/ttyACM0`: no holder.
3. `mmcli -L`: "No modems were found".
4. `journalctl -k` showed no `usb 1-10`/`ttyACM` lines since 08:46:33.

**Tool.** `host/bench_b02_ver.py` (pyserial 3.5), run as `python3 -I host/bench_b02_ver.py /dev/ttyACM0 bench/private/b02-ver-20261207.jsonl`, exit 0.

**Settings.** One open at 38400 8N1, with no flow control. The port opened with DTR asserted, as is pyserial's default. Session wall clock: 08:56:17Z to 08:56:23Z.

**Bytes sent.** Exactly once: `76 65 72 0d 0a` (`ver` CR LF). Nothing else was written.

**Trace.** Times are monotonic seconds from just before `open()`:

| t (s) | event | bytes (hex) |
|---|---|---|
| 0.000445 | open | |
| 1.696388 | rx | `22 28 46 40 2e e1` (`"(F@.` then 0xE1) |
| 3.007361 | tx | `76 65 72 0d 0a` |
| 6.017164 | close, after 3 s with no rx after the send | |

**Response to `ver`.** None. Zero bytes arrived between the send and the close. The 6 bytes received during the silent window are not a recognisable `AA-30 ZERO` line. Their origin is NOT DETERMINABLE. Possible sources include a line transient during the Uno reset or bootloader, and analyzer output at a different rate; both are inference only. There was no retry and no second session.

**Reset observation.** Indirect only. The DTR-asserting open is expected to reset an Uno R3, and the 6-byte burst at 1.70 s falls inside the expected bootloader window. Neither the LEDs nor the board were observed. After the run, the kernel log showed no re-enumeration of `usb 1-10`, `mmcli -L` reported no modems, ModemManager logged nothing, and `fuser` showed no holder.

**Cause of the missing reply.** NOT DETERMINABLE from this session. Unverified factors:
- which stock variant is installed (D01);
- the analyzer's UART jumper (D02);
- analyzer power;
- the bridge wiring.

The 38400 rate rests on the stock source, not on a measurement.

**Result: FAIL.** The procedure executed as approved, but the identification objective was not met. **Deviations:** the pre-open gate was revised as described above, and the silent window was 3.0 s, longer than the 2.5 s minimum. **Raw log:** `bench/private/b02-ver-20261207.jsonl` and `.raw`, private and not in Git. **Next:** none authorised. Any further session needs new approval.

## BR-2026-12-07-02 — bridge reflash (held) and flash backup

- **Approval:** Alex, 2026-12-07, question dialog, relayed by the coordinator: "flash it with the standard template rig expert suggests". The coordinator added a flash readback before any write.
- **Sketch:** RigExpert `AA-30_ZERO_serial_repeater.ino` from https://github.com/RigExpertDev/AA-30.ZERO , commit e3ae122 (master's head when re-fetched), sha256 `59a8ef38c61097e6a6d2febcac675691f2851c298b53f275bb7e2acec1d66323`. It is byte-identical to the earlier fetch. Kept in `bench/private/sketch/` and not committed, because the repo declares no licence.
- **Toolchain:**
  - arduino-cli 1.5.0 and core `arduino:avr@1.8.8` (avr-gcc 7.3.0-atmel3.6.1-arduino7, avrdude 8.0.0-arduino1), installed under `~/.arduino15`.
  - `TMPDIR` and `--build-path` were set under `bench/private/`. `--build-cache-path` is deprecated in this version.
  - Compile: `--fqbn arduino:avr:uno`, rc 0. The sketch uses 3120 bytes of flash (9%) and 301 bytes of globals. Hex sha256 `574e9facc1513d082adacae5828a4a4b77fae798d4286ba562f602f41f1adb50`.
- **Pre-flash gates (09:10Z):** all four passed:
  1. One device, `2341:0043`.
  2. `fuser`: no holder.
  3. `mmcli -L`: "No modems were found".
  4. No `usb 1-10` lines since 08:46:33.
- **Backup:** started 09:10:25Z with `avrdude -C <core>/etc/avrdude.conf -p atmega328p -c arduino -b 115200 -P /dev/ttyACM0 -U flash:r:bench/private/uno-flash-backup-20261207.hex:i`, rc 0, "Reading | 100% 4.28s", 32768 bytes. File sha256 `f5aa04f1a2b2054fc5f82505af1be4237e42d2c258c2d4f5030f3bac5e725ed3`. Private, not in Git.
- **Backup content (read-only analysis):**
  - The application area is used up to 21204 bytes, and the bootloader region (0x7E00 and up) holds 496 non-FF bytes.
  - The compiled stock sketch does **not** match the backup.
  - The application strings are those of a load-cell calibration program, for example "Start calibration:", "Remove any load applied to the load cell.", "Timeout, check MCU>HX711 wiring and pin designations".
  - **The installed firmware is not a serial passthrough.** This contradicts O1 (REFERENCES.md:7).
  - Inference, not verified: this is consistent with B02 getting no `ver` reply, and the 6-byte burst may be that program's start-up output at another rate.
  - Whether this Uno is the board that carries the AA-30.ZERO is NOT DETERMINABLE from the host.
- **Upload: NOT RUN.** It was held by this worker before any write, because the backup contradicts the premise of the ruling (a failed passthrough bridge), and the overwrite would erase a different program. The board flash is unchanged.
- **B02 post-flash rerun: NOT RUN**, because there was no flash.

*Superseded the same day by the upload and rerun below.*

### Upload, 2026-12-07, after Alex's second ruling

- **Ruling:** Alex, 2026-12-07, question dialog, relayed by the coordinator, made with the HX711 backup evidence in front of him: "It's the analyzer's Uno: flash".
- **Pre-flash gates:** all four passed again. The backup was unchanged (sha256 `f5aa04f1…25ed3`).
- **Upload, one attempt (09:14:20Z to 09:14:23Z):** `arduino-cli upload --fqbn arduino:avr:uno -p /dev/ttyACM0 --input-dir bench/private/build --verbose`, rc 0.
  - avrdude 8.0-arduino.1 reported "Device signature = 1E 95 0F", bootloader "HW Version 3, FW Version 4.4", and "3120 bytes of flash written".
  - **Deviation:** arduino-cli passes `-V` (no verification) unless `--verify` is given, so the upload itself did not verify.
- **Separate read-only verification (09:14:34Z):** `avrdude ... -U flash:v:<build>/AA-30_ZERO_serial_repeater.ino.hex:i`, rc 0, "3120 bytes of flash verified". This was a read only, with no second write.
- **Result: PASS.** The Uno now runs RigExpert's stock repeater, commit e3ae122. The backup of the previous load-cell program is kept privately.

### B02 rerun after the flash, 2026-12-07: PASS

- **Gates:** all four passed immediately before the open. `host/bench_b02_ver.py` was unchanged.
- **Session:** `python3 -I host/bench_b02_ver.py /dev/ttyACM0 bench/private/b02-ver-20261207-postflash.jsonl`, rc 0, 09:14:41Z to 09:14:47Z, 38400 8N1, one open.
- **Bytes sent:** once, `76 65 72 0d 0a` (`ver` CR LF). Nothing else was written.

| t (s) | event | bytes (hex) |
|---|---|---|
| 0.000277 | open | |
| 3.011131 | tx | `76 65 72 0d 0a` |
| 3.031394 | rx | `41 41 2d 33 30 20 5a 45 52 4f 20 31 35 30 0d 0a` |
| 6.034278 | close, after 3 s with no further rx | |

- **Verbatim reply:** `AA-30 ZERO 150\r\n`, 16 bytes, about 20 ms after the send. The command was not echoed. The reply is CRLF-terminated, and the lowercase command was accepted.
- **Silent window:** no bytes were received. **Reset:** indirect only, since the DTR-asserting open is expected to reset the Uno, and the board was not observed.
- **After the session:** no re-enumeration of `usb 1-10`, `mmcli -L` reported no modems, ModemManager logged nothing, and `fuser` showed no holder.
- **Result: PASS.** Deviations: the pre-open gate revision, as for the first session.

## BR-2026-12-07-03 — B03 first sweep and B04

- **Approval for B03:** Alex, 2026-12-07, in his own words, relayed by the coordinator: "no need to be so worried, I have used this device before. plese proceed. it i need to i wull unplug it." The coordinator reads this as approval of B03, with Alex as the RF-off method (USB unplug) and no independent observer.
- **B04: WAIVED BY OWNER.** This is not PASS. No independent RF-off evidence was taken.
- **B03: NOT RUN yet.** The tool `host/bench_b03_sweep.py` was written and dry-run offline against a fake serial object only: no port and no hardware. It waits for the coordinator's go. *Superseded by the run below.*
- **RF state note.** RF state is UNKNOWN whenever the board is powered, not only after `frx`. RigExpert's page says the analyzer can be automated to "perform periodic measurements immediately after the power is applied" ([REFERENCES R4](REFERENCES.md#sources-added-2026-12-07), Wayback snapshot of the getting-started page, `wb_old.html.txt:117`; CAPABILITY_SURVEY [3]). This is a record note, not a tool gate.
- **Token.** `bench/private/approvals/B03.json`, bound to this record ID, records Alex's ruling as relayed by the coordinator from his own message. It is single-use: the tool refuses if `B03.json.used` exists or the log exists.
- **Repo clauses overridden for this sweep:** see DECISIONS "B03 override".

### B03 run, 2026-12-07: PASS (single sweep into the dummy load)

- **Go:** the coordinator, after the RF_PLAN review, under Alex's ruling above.
- **Session:** `python3 -I host/bench_b03_sweep.py /dev/ttyACM0 bench/private/approvals/B03.json bench/private/b03-sweep-20261207.jsonl`, 09:21:20Z to 09:21:29Z, exit 0.
  - The four gates passed. The token was consumed to `B03.json.used`.
  - The offline fake-serial tests passed before the run.

| t (s) | dir | bytes |
|---|---|---|
| 3.005546 | tx | `ver\r\n` |
| 3.025796 | rx | `AA-30 ZERO 150\r\n` |
| 3.026123 | tx | `fq14500000\r\n` |
| 3.046274 | rx | `OK\r\n` |
| 3.046605 | tx | `sw1000000\r\n` |
| 3.066939 | rx | `OK\r\n` |
| 3.067268 | tx | `frx2\r\n` (no write after this) |
| 3.148627-3.311435 | rx | records and the trailing reply below, in 4 chunks |

Verbatim records, in MHz, ohm and ohm:

```
14.000000,58.825234,-1.480794
14.500000,58.913628,-1.477532
15.000000,58.842029,-1.621352
OK
```

- **Count and completion.** Three records against `frx2`, which is the **N+1** profile and agrees with the FRX10 example. The trailing `OK` arrived with the last record, 244 ms after `frx`. The port closed after 5 s of quiet, with no abort and no bad lines.
- **Reference impedance and calibration:** not stated by the device; NOT DETERMINABLE. The readings are uncalibrated.
  - The readings (about 58.8 ohm, -1.5 ohm) are what the analyzer reported for the attached load.
  - Whether that load is a 50-ohm dummy is the owner's report, not verified here.
- **RF state after the run:** UNKNOWN. The device was left plugged in, and Alex, at the bench, is the RF-off method. No independent observer was used (B04 waived by owner).
- **Result: B03 PASS.** It is one sweep and is not a repeatability or calibration result. **B04: WAIVED BY OWNER.**
- **Raw log:** `bench/private/b03-sweep-20261207.jsonl`, private.

## BR-2026-12-07-04 — B04-off: one sweep, then `off` once

- **Approval:** Alex's Ruling B, 2026-12-07, question dialog, relayed by the coordinator (ymir). He chose "Test once, dummy load", whose option text read: "One session: a small frx into the dummy load, then `off`, with every byte logged. If it acks, the kiosk gains a software stop after each sweep. You stay the backstop by unplugging." (DECISIONS "Rulings A and B").
- **Scope:** one session. `ver`, `fq14500000`, `sw1000000`, `frx2`, then `off` CRLF exactly once, only after the trailing `OK` to `frx`. No retry and no second session. `ON` is not sent.
- **Fixture (owner condition in the ruling, not observed by the agent):** dummy load on the SMA, no antenna, no transmitter path. Alex is the RF-off method, by unplugging the Uno's USB.
- **Tool:** `host/bench_b04_off.py`, modelled on `bench_b03_sweep.py`. It has the same four pre-open gates, the same 3 s silent window, strict replies and a single-use token. Offline tests: `tests/test_b04_off_tool.py` (fake serial only).
- **Token:** `bench/private/approvals/B04-off.json`, created by the worker. It records Ruling B as relayed by the coordinator, and is consumed before the open.
- **What an `OK` to `off` shows:** only that the analyzer accepted the command. It is not independent evidence that RF stopped, so `rf_off_verified` stays false (CAPABILITY_SURVEY §3.2).

### B04-off run, 2026-12-07: PASS (`off` acknowledged; RF-off not verified)

- **Session:** `python3 -I host/bench_b04_off.py /dev/ttyACM0 bench/private/approvals/B04-off.json bench/private/b04-off-20261207.jsonl`, from 09:56:27Z to 09:56:36Z, exit 0.
  - The four gates passed: one device `['ttyACM0'] 2341:0043`, no holder, "No modems were found", and 0 re-enumeration lines.
  - The token was consumed to `B04-off.json.used` before the open.
  - The offline tests (`tests/test_b04_off_tool.py`, 11) passed before the run.

| t (s) | dir | bytes |
|---|---|---|
| 3.010146 | tx | `ver\r\n` |
| 3.030321 | rx | `AA-30 ZERO 150\r\n` |
| 3.030587 | tx | `fq14500000\r\n` |
| 3.050770 | rx | `OK\r\n` |
| 3.051031 | tx | `sw1000000\r\n` |
| 3.071201 | rx | `OK\r\n` |
| 3.071445 | tx | `frx2\r\n` |
| 3.152203 | rx | `14` |
| 3.233063 | rx | `.000000,58.377077,-1.067857\r\n14.500000,58.507407,-1.090585\r\n` |
| 3.313726 | rx | `15.000000,58.578364,-1.245552\r\nOK\r\n` |
| 3.313857 | tx | `off\r\n`, once (the last write) |
| 3.333964 | rx | `OK\r\n` |
| about 8.33 | close, after 5 s of quiet | |

- **Verbatim reply to `off`:** `OK\r\n` (hex `4f4b0d0a`), about 20 ms after the send. No other bytes arrived after `off`.
- **Sweep.** Three records followed by `OK`, the N+1 profile, which agrees with B03. The readings are uncalibrated, and the reference impedance is NOT DETERMINABLE.
- **What this shows.** Firmware 150 accepts `off` after a completed sweep and replies `OK`. This answers CAPABILITY_SURVEY ND-01 for `off` only, from one observation.
- **What it does not show.** Whether RF stopped at the port is NOT DETERMINABLE, because no independent observer was present (ND-02). `rf_off_verified` is false. RF state after the session is UNKNOWN, and Alex, at the bench, is the RF-off method.
- **After the session:** no re-enumeration of `usb 1-10`, `mmcli -L` reported no modems, and `fuser` showed no holder.
- **Result: B04-off PASS** for the objective "is `off` acknowledged". B04's independent RF-off evidence is still not taken.
- **Raw log:** `bench/private/b04-off-20261207.jsonl`, private.

## BR-2026-12-07-05 — first real kiosk `sweep` under the standing approval

- **Approval basis:** Alex's Ruling A, option chosen "Standing: manual, dummy load" (DECISIONS "Rulings A and B"). The option read: "Any sweep a person triggers from the kiosk is approved while the analyzer sits on the bench into a dummy load. One sweep per click: no schedule, no loop, no retry. Antenna use stays out."
- **Who triggered it:** the coordinator (ymir), on Alex's instruction "continue until you need me", as relayed in the worker brief. A coding agent ran the command.
- **Standing file:** the worktree's `config/local-standing-approval.json` is a copy of the coordinator's file in the main checkout. `cmp` found them byte-identical (sha256 `574529f9…0494c`). The file was not edited.
- **Fixture (owner condition in the ruling, not observed by the agent):** a dummy load on the SMA, no antenna and no transmitter path. Alex is the RF-off method, by unplugging the Uno's USB.
- **Earlier runs of the kiosk path:** against the mock only. This is its first run against the device.

### Rehearsal and timing check

- **Simulated rehearsal:** run from `host/` with the same arguments and `--simulate` in place of `--port`/`--standing`. Result: exit 0, `COMPLETE`, `approval_basis.kind` `simulation` and accepted, 51 of 51 records, `post_sweep_off.verdict` `OK`.
- **Deadline check before the real run:** the 20 s hard deadline is measured from `frx` (`host/greybeard_aa30zero/transaction.py:308`). At B03's rate of about 81 ms per point, 51 records take about 4.1 s. That is inside the 20 s hard deadline and far inside the 5 s inter-record deadline. No code was changed.

### Real run, 2026-12-07: COMPLETE

- **Command:** run from `host/`:
  `python3 -m greybeard_aa30zero sweep --port /dev/ttyACM0 --standing --center-hz 15030000 --span-hz 29940000 --points 50 --off-after-sweep`
  It ran from 10:09:51Z to 10:10:06Z and was run once, with no retry.
- **Result:** `status` `COMPLETE`, `reason` `OK`, exit 0, and nothing on stderr. `approval_basis.kind` was `standing` and accepted. The profile was `aa30zero-fw150-bench`. `rf_state` was `UNKNOWN`, and `transmitter_permission` was false.
- **Request:** 60,000 Hz to 30,000,000 Hz, `frx50`.
- **Bytes sent, in order:** `ver`, `fq15030000`, `sw29940000`, `frx50` and `off`, each followed by CRLF. Each was sent once, and nothing else was written.

| t (s) | dir | bytes |
|---|---|---|
| 0.000309 | open | |
| 3.005165 | tx | `ver\r\n` |
| 3.025649 | rx | `AA-30 ZERO 150\r\n` complete (2 chunks from 3.015400) |
| 3.025830 | tx | `fq15030000\r\n` |
| 3.046882 | rx | `OK\r\n` |
| 3.047202 | tx | `sw29940000\r\n` |
| 3.057521 | rx | `OK\r\n` |
| 3.057826 | tx | `frx50\r\n` |
| 6.999670 | rx | last record, then the trailing `OK\r\n` |
| 10.000098 | tx | `off\r\n`, once, after the 3 s quiet window |
| 10.010227 | rx | `OK\r\n` |
| 15.011384 | close, after 5 s of quiet | |

- **Count:** 51 records against `frx50`, `count_expected` 51 and `count_received` 51. That is the **N+1** profile (50 + 1, not 50), which agrees with B03 and B04-off. The trailing `OK` was present. The parse flagged nothing, and no data was quarantined.
- **Timing:** the sweep took 3.94 s from `frx` to the trailing `OK`, about 77 ms per point, which agrees with B03.
- **`post_sweep_off`:** `sent` true. `reply` `OK\r\n` (hex `4f4b0d0a`), about 10 ms after the send. `verdict` `OK`, `end` `quiet`, `rf_off_verified` false. The `OK` shows only that the analyzer accepted `off`. Whether RF stopped is NOT DETERMINABLE (D05), and RF state after the run is UNKNOWN.
- **After the run:** `fuser /dev/ttyACM0` reported no holder (rc 1).

### Readings (uncalibrated, reference 50 ohm assumed by the tool)

The readings are uncalibrated, and the device does not state its reference impedance. SWR is the tool's computation against 50 ohm.

- **Minimum SWR:** 1.143, at 25.8084 MHz.
- **Maximum SWR:** 1.154, at 22.2156 MHz.
- **R range:** 56.922 to 57.550 ohm.
- **X range:** -2.228 to +0.028 ohm. X drifts from about -0.3 ohm at 60 kHz to about -2.0 ohm at 30 MHz.

The 51 records are summarised here and not listed in full. Selected verbatim records, in MHz, ohm and ohm:

```
0.060000,57.437553,-0.282779
15.030000,57.292997,-0.947070
22.215600,57.533240,-1.450402
25.808400,56.922493,-1.794716
30.000000,57.167363,-2.013736
```

### Deviations and observations

- **Deviation:** none from the brief.
- **Observation:** R near 14-15 MHz reads about 57.2-57.4 ohm. B03 and B04-off read about 58.4-58.9 ohm at 14.0-15.0 MHz. The cause of the roughly 1.5 ohm difference is NOT DETERMINABLE from software, because the readings are uncalibrated and the load was not observed.

**Result: PASS.** The kiosk `sweep` completed once against the device under the standing approval, and `off` was acknowledged. This is one sweep. It is not a repeatability or calibration result.

**Raw output:** `bench/private/kiosk-val-20261207.json` (stdout) and `bench/private/kiosk-val-20261207-sim.json` (the rehearsal), both private.
