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
