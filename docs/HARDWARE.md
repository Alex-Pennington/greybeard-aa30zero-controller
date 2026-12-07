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
