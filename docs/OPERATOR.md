# Bench operator's guide

For the person at the bench running sweeps under Alex's Ruling A: "Any sweep a person triggers from
the kiosk is approved while the analyzer sits on the bench into a dummy load. One sweep per click:
no schedule, no loop, no retry. Antenna use stays out." (DECISIONS "Rulings A and B").

Ruling C (DECISIONS "Ruling C", 2026-12-07) widens it: "Standing approval also covers kiosk sweeps
into an open, a short, a 50 Ω load, or a coax with no far-end connection or with a resistor on it.
Still bench only, one sweep per click, never an antenna or transmitter path." Ruling C applies only
when the coordinator has written the standing file in the Ruling C form. Under a Ruling A file, the
dummy load is still the only fixture.

**Every sweep transmits.** The analyzer puts out about +13 dBm on every frequency it steps through
(CAPABILITY_SURVEY §2, §7.2).

## 1. Connect

1. With the USB cable unplugged, put the fixture on the analyzer's SMA: the 50-ohm dummy load, or,
   under Ruling C only, an open, a short, a 50 Ω load standard, or a bench coax with nothing on its
   far end or a resistor on it. Touch the cable shield to ground before you connect it. The
   vendor's manual warns against static discharge, and says to connect the cable to the analyzer
   before connecting the analyzer to the computer [1] (CAPABILITY_SURVEY §7.1).
2. The analyzer sits on the Uno in the stock plug-on arrangement. Plug the Uno's USB into Saga. It
   appears as `/dev/ttyACM0`, USB ID `2341:0043` (BENCH_RECORD BR-2026-12-07-01).
3. Nothing goes on the barrel jack or VIN. The analyzer's power comes from the Uno's USB, so
   unplugging the USB is what turns it off (RF_PLAN §1, inference).

From the moment the USB is plugged in, treat the RF state as UNKNOWN. Whether the analyzer emits RF
at power-up is NOT DETERMINABLE (BENCH_RECORD.md:152, CAPABILITY_SURVEY ND-02).

## 2. Check the fixture

Before every session, and every time you change the fixture, look at the SMA:

- The fixture you will name with `--fixture` is on it, and nothing else: no tee, no antenna, no
  tuner, no radio, and no path to any transmitter. A bench coax (Ruling C only) ends open or in a
  resistor, on the bench, and goes nowhere else.
- No antenna connected to anything is within reach of the analyzer while the station can transmit
  (§5 below).

> **Superseded 2026-12-07 by Ruling C.** This section read "Check the load", and its first check
> read: "The dummy load is on it, and nothing else: no tee, no coax run, no antenna, no tuner, no
> radio, and no path to any transmitter (RF_PLAN §3, attestation 2)." Under a Ruling A file that is
> still the check.

The software cannot check any of this (AGENTS.md:6). Your look is the check, and `--fixture` only
records what you say is there.

## 3. Run a sweep

The greybeard-ale-public kiosk does not yet have a sweep button (INTEGRATION.md). Run the same
command it will run, from `host/` on Saga:

```sh
python3 -m greybeard_aa30zero sweep --port /dev/ttyACM0 --standing \
    --center-hz 15030000 --span-hz 29940000 --points 50 --off-after-sweep
```

This is the command recorded in BR-2026-12-07-05. It sweeps 60 kHz–30 MHz in 51 points and takes
about 15 s. To try the same command with no RF, replace `--port /dev/ttyACM0 --standing` with
`--simulate`.

- Name the fixture with `--fixture`: `dummy-load` (the default when you leave it out), `open`,
  `short`, `load`, `coax-open` or `coax-terminated`. The name goes into the output
  (`approval_basis.fixture`, `metadata.fixture`) marked `verified_by_software: false`. Under a
  Ruling A file, anything but `dummy-load` is refused with `APPROVAL_REQUIRED` and nothing is sent.
- One command is one sweep. To sweep again, run it again. Never wrap it in a loop, a timer or a
  retry.
- `BUSY` means another sweep holds the lock. Wait for it to end; do not force it.
- `APPROVAL_REQUIRED` with "no standing approval" means `config/local-standing-approval.json` is
  missing. Only the coordinator creates that file. Do not write one.

## 4. Read the output

The command prints one JSON object (field reference: [host/README](../host/README.md)).

| Look at | Meaning |
|---|---|
| `status` | `COMPLETE` (exit 0) means all records arrived and passed the checks. `REFUSED` or `NOT_RUN` (exit 1) means `frx` was not sent. `PARTIAL` or `INVALID` (exit 4) means `frx` was sent and the data is quarantined, so do not use it |
| `records[].record` | the analyzer's own numbers: `raw_frequency_mhz`, `resistance_ohm` (R) and `reactance_ohm` (X), as strings, exactly as received |
| `records[].metrics.swr` | SWR computed by the tool against `reference_ohm` (50 by default); a 50-ohm match is 1.0 |
| `metrics.validity`, `flags` | `VALID`, `FLAGGED` (for example `SWR_BEYOND_SPECIFIED_RANGE`) or `INVALID` (for example `PASSIVITY_VIOLATION`); nothing is clamped |
| `validity.calibration` | always `UNCALIBRATED` today. Readings carry the analyzer's, lead's and load's errors |
| `validity.simulated` | true for `--simulate`. Simulated numbers are not measurements |
| `post_sweep_off.verdict` | `OK` means the analyzer accepted `off`. It does **not** mean RF stopped (`rf_off_verified` is always false) |
| `rf_state` | always `UNKNOWN` |
| `approval_basis.ruling`, `approval_basis.fixture` | the ruling the sweep ran under, and the fixture you named. The fixture is your label, not a measurement |

What to expect from the dummy load: about 57–59 ohm and SWR about 1.14–1.18 against 50, not 50 ohm
and 1.0. The cause is NOT DETERMINABLE (BR-2026-12-07-03, -05). Inference: a reading far from
that suggests the load or the lead has changed. Stop and look before sweeping again.

## 5. RF state UNKNOWN: when to unplug

"RF state UNKNOWN" means no one knows whether the analyzer is still putting out RF. No end-of-sweep
`OK`, timeout, port close or `OK` to `off` has ever been checked against an independent receiver
(DECISIONS D05; B04 WAIVED BY OWNER). **Unplugging the Uno's USB cable is the only RF-off.**

Unplug it:

- when you finish a session, or step away from the bench;
- before you touch the SMA, the load or the lead;
- at once, if a run ends `PARTIAL` or `INVALID`, or if anything at the bench is abnormal: heat, a
  smell or a warm load (RF_PLAN §4). The LEDs are not an RF indicator (CAPABILITY_SURVEY §4.1).

## 6. Never

- **Never connect an antenna to the analyzer while the station transmitter can transmit**, and
  never put it on or near the station's antenna path. An ALE station transmits on its own
  schedule. Its signal on a nearby antenna can damage the analyzer, and no input rating is
  published (CAPABILITY_SURVEY §7.1, ND-12). Ruling A keeps antenna use out altogether, and Ruling C
  says "never an antenna or transmitter path". A bench coax under Ruling C ends open or in a
  resistor, never at an antenna.
- **Never put the analyzer inline** between a radio, amplifier or tuner and an antenna
  (HARDWARE.md, "RF safety boundary").
- **Never send `BOOTLOADER`**, or `FLASHE`, `FLASHW` or `FLASHS`, from any program. `BOOTLOADER`
  switches the analyzer into a 115200-baud loader that the 38400 bridge cannot reach
  (CAPABILITY_SURVEY §3.5, §7.3). The host tool cannot send them. Do not point a terminal program or
  AntScope2 at the port without a bench ruling. AntScope2 sends commands outside the tested set,
  and its update menu sends `BOOTLOADER` (CAPABILITY_SURVEY U20).
- **Never flash the analyzer, and never flash anything through the Uno.** The analyzer stays on
  firmware 1.5 by Alex's ruling, and the vendor says "Don't use Arduino" for updates [2]
  ([firmware/README](../firmware/README.md)). The Uno itself is reflashed only on a new ruling.
- Never run sweeps on a schedule, in a loop or as automatic retries.

## References

[1] Rig Expert Ukraine Ltd., "AA-30 / AA-54 Antenna Analyzer User's manual." [Online]. Available:
https://web.archive.org/web/20241204022659/https://rigexpert.com/files/product_documentation/aa3054/aa-30-54-manual.pdf

[2] A. Antonov, "New firmware for AA-30 ZERO," RigExpert blog. [Online]. Available:
https://web.archive.org/web/20260207170909/https://old.rigexpert.com/new-firmware-for-aa-30-zero/
