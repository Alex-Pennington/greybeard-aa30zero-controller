# Blank bench record — not an authorization

Record ID/date/operator/reviewer; gate and explicitly approved scope; redacted device/Uno versions and existing bridge evidence; host OS and USB settings; supply and wiring; isolated fixture and independent transmitter isolation; known passive loads/instruments/calibration/uncertainty; reference plane/adapters; approved stimulus and limits; raw command/response trace (no station data); count/completion/RF-off evidence; measured impedance/error/repeatability; result PASS/FAIL/BLOCKED/NOT RUN; deviations, corrective action, next approved gate. Keep real records private. Stop on unexpected RF, unsafe route, lost inhibit, incorrect voltage, abnormal behavior or invalid observations. No test involving transmitter power at analyzer input.

## BR-2026-12-07-01 — B01 inventory, B02 identification

- **Approval:** Alex, 2026-12-07, question dialog, relayed by the coordinator. Scope B01 and B02 only. No RF; no `fq`, `sw` or `frx`. B03 and B04 held.
- **Independent safety review (AGENTS.md:6):** none named in the approval. The B02 session was not run, so this question was never reached.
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

### B02 — single `ver` session: NOT RUN

The session was held because B01 is blocked. No port was opened, and no bytes were sent or received. Reset behaviour was not observed. The host baud for the run would have been 38400 8N1 (see DECISIONS.md D02).
