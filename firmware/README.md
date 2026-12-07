# Existing firmware — preserve

Owner reports an Arduino Uno with serial passthrough already installed. No replacement sketch, upload or firmware readback in scope. Obtain owner-supplied source/configuration or observed bench evidence at M2. Firmware directory is documentation only; no code yet.

> **Superseded 2026-12-07: the Uno did not hold a passthrough, and it now runs RigExpert's stock
> repeater.**
>
> - A flash readback before any write showed a load-cell calibration program with HX711 strings,
>   such as "Timeout, check MCU>HX711 wiring and pin designations". It was not a serial bridge
>   (BENCH_RECORD BR-2026-12-07-02). The owner report O1 did not describe the installed firmware
>   (DECISIONS "D01 update").
> - Alex ruled, with that evidence in front of him: "It's the analyzer's Uno: flash" (DECISIONS
>   "D01/D02/D03 update"). The Uno was flashed with RigExpert's `AA-30_ZERO_serial_repeater.ino`
>   [1], commit e3ae122, built with arduino:avr 1.8.8 (3120 bytes). It was read back and verified
>   against the build hex (BR-2026-12-07-02).
> - The repeater runs the Uno's USB serial at 38400 8N1. It talks to the analyzer over
>   SoftwareSerial at 38400, with RX on D4 and TX on D7 (DECISIONS D02, citing
>   `AA-30_ZERO_serial_repeater.ino:11-16` in [1]).
> - The 32768-byte backup of the previous program (`uno-flash-backup-20261207.hex`) is kept
>   privately under `bench/private/`, outside Git (BR-2026-12-07-02).
> - The sketch itself is not filed here, because [1] declares no licence (DECISIONS "Licence of
>   sources"). This directory still holds no firmware.
> - The flash ruling covers RigExpert's stock repeater only. AGENTS.md:4 ("Never flash the
>   installed Uno bridge or analyzer") is unchanged and binds every other upload.

## Analyzer firmware

- The analyzer reports `AA-30 ZERO 150` (BR-2026-12-07-02). Inference: this is firmware 1.5, the
  first public release (CAPABILITY_SURVEY §2, ND-08).
- **Alex's ruling: the analyzer firmware stays on 1.5.** In his question dialog on 2026-12-07 he
  chose the option "Stay on 1.5 (Recommended)". That is the option label, not his sentence. The
  option text and its revisit trigger (VHF use) are in [DECISIONS](../docs/DECISIONS.md),
  "Analyzer firmware ruling".
- This agrees with AGENTS.md:4 ("Never flash ... analyzer"). It also agrees with the vendor's
  instruction for updates: "We strongly recommend updating the analyzer firmware using a
  USB-to-UART adapter. Don't use Arduino." [2] (CAPABILITY_SURVEY §4.4). An update would also
  change the identification string that the host profile matches (CAPABILITY_SURVEY §2).
- Never send `BOOTLOADER` to the analyzer. It switches the analyzer into a 115200-baud loader that
  the 38400 bridge cannot reach (CAPABILITY_SURVEY §3.5). The host tool has no path that can send
  it ([README](../README.md), safety model).

## References

[1] RigExpert Ukraine Ltd., *AA-30.ZERO*, GitHub repository RigExpertDev/AA-30.ZERO, commit
e3ae122. Licence: none declared. https://github.com/RigExpertDev/AA-30.ZERO

[2] A. Antonov, "New firmware for AA-30 ZERO," RigExpert blog. [Online]. Available:
https://web.archive.org/web/20260207170909/https://old.rigexpert.com/new-firmware-for-aa-30-zero/
