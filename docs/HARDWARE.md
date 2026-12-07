# Hardware interface — design evidence, not a wiring guide

Owner reports original AA-30.ZERO already connected to Arduino Uno with serial passthrough firmware (O). Uno variant, firmware source/build, jumper configuration, actual wiring, USB bridge, host rate and power arrangement unknown. Preserve hardware and firmware; request owner-supplied sketch or configuration, not automatic readback or upload.

| Parameter | D: manufacturer specification |
|---|---|
| Frequency | 60 kHz–30 MHz, entry resolution 1 Hz |
| Reference systems | 25, 50, 75, 100 ohms |
| SWR, R, X | 1–100; 0–10000 ohms; -10000–10000 ohms |
| RF | SMA, square-wave stimulus, +13 dBm into 50 ohms (~20 mW) |
| Supply | external 5 V, 150 mA maximum analyzer only |
| UART | 38400 baud native; TTL-level, not RS-232 |
| PCB | 55 x 69 x 5 mm, 65 g published; 4 LEDs; 0–40 C |

S1–S2 identify UART1 pins 0/TX1, 2/RX1 and UART2 pins 4/TX2, 7/RX2 (analyzer perspective); default UART2. RigExpert Uno example receives on Uno D4 and transmits D7, with D0/D1 for PC link. Do not assume actual installed wiring; verify pin directions by board evidence. Two example bridge styles: bit-level passthrough and SoftwareSerial; example code and host sample use differing rate settings (38400 and 115200). Actual host baud, framing and reset behavior TBD; no blind baud probing. (2026-12-07: the host baud of 38400 8N1 is evidenced from the stock RigExpert example source; see DECISIONS.md D02. Framing and reset behavior on this unit remain unverified. One session at 38400 got no `ver` reply; see BENCH_RECORD BR-2026-12-07-01.) USB DTR/RTS open can reset Uno; verify behavior on isolated fixture before actual connection. No direct RS-232 or 3.3 V adapter assumption. Verify USB/5 V supply budget, ground, backfeed, power sequence, signal levels, board variant and cable.

## RF safety boundary
No documented safe external transmitter input rating established from cited specifications. +13 dBm is output, not input tolerance. Never insert board inline between exciter/PA/tuner and antenna. Initial hardware use only in physically isolated rated passive test fixture with no transmitter path; no live work by coding agent. Future shared antenna path requires separate qualified RF switch/isolation design, power-rated components, independent interlock, verified position feedback and external RF/absence detection. Calculate required isolation only after manufacturer-approved allowable input and transient limits established; no guessed dB target. Analyze switching transients, relay welding, power loss, other transmitters and lightning/static risk. Mechanical switch command does not prove route isolation. No software-only protection, no direct GPIO power switching, no assumed safe terminator. Do not use the Uno passthrough as the independent safety controller. Optional separate controller and hardware inhibit, subject to approval.

## Bench facts established — 2026-12-07

> *Superseded 2026-12-07: the first paragraph above. The Uno did not run a serial passthrough: it
> held an HX711 load-cell program. It now runs RigExpert's stock repeater by Alex's ruling, so
> "preserve hardware and firmware ... not automatic readback or upload" no longer describes the
> bridge (BENCH_RECORD BR-2026-12-07-02; DECISIONS "D01/D02/D03 update"). The RF safety boundary
> above was overridden for the single B03 sweep (DECISIONS "B03 override"). Ruling A allows
> bench, dummy-load kiosk sweeps with no antenna (DECISIONS "Rulings A and B"). Both rest on the
> owner's attestation of the fixture, not on observation.*

| Fact | Value | Basis |
|---|---|---|
| Uno | Arduino Uno R3, USB `2341:0043`, `cdc_acm`, `/dev/ttyACM0` `root:dialout 0660` | BR-2026-12-07-01 (observed) |
| Uno firmware | RigExpert `AA-30_ZERO_serial_repeater.ino`, commit e3ae122, 3120 bytes, verified by readback | BR-2026-12-07-02 (observed) |
| Host link | 38400 8N1, no flow control; `ver` answered at that rate | DECISIONS "D01/D02/D03 update" (measured) |
| Analyzer UART | The repeater uses D4 (RX) and D7 (TX), which match the default UART2. The jumper was not inspected. | DECISIONS D02 (inference) |
| Analyzer firmware | `AA-30 ZERO 150` | BR-2026-12-07-02 (observed) |
| Reset on open | expected from DTR; the board was not observed | BR-2026-12-07-02 (unverified) |
| Analyzer power | from the Uno's USB-fed 5 V rail | RF_PLAN §1 (inference, not observed) |
| Fixture | dummy load on the SMA, no antenna, no transmitter path | owner attestation in BR-2026-12-07-03 to -05 (not observed) |
| Response time | `ver`, `fq`, `sw` and `off` answer in about 10–20 ms. `frx2` takes 244 ms, and `frx50` takes 3.94 s (about 77–81 ms per point). | BR-2026-12-07-03, -05 (observed) |
| Readings into the fixture | R 56.9–58.9 ohm, X −2.2 to +0.03 ohm, uncalibrated | BR-2026-12-07-03 to -05 (observed; the cause of the offset from 50 ohm is NOT DETERMINABLE) |
