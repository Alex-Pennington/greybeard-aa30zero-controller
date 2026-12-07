# Roadmap

| Milestone | Scope | Evidence gate |
|---|---|---|
| M0 | Design baseline | owner review; draft complete |
| M1 / v0.1.0 | Offline simulator, parsing, math, safety model, exports | T01–T20 pass; no hardware access |
| M2 / v0.2.0 | Inventory installed Uno bridge; explicit serial adapter design | owner-supplied firmware evidence and isolated USB reset/baud characterization; no reflash |
| M3 / v0.3.0 | Manually supervised identification/measurement in isolated passive fixture | verified serial profile, FRX completion and RF-off behavior, known reference loads |
| M4 / v0.4.0 | Calibration, measurement plane, repeatability, diagnostic plots | uncertainty and calibration records; safe bounded measurement |
| M5 / v0.5.0 | Optional shared-antenna integration design, host dashboard | independent inhibit and RF isolation verified; no automatic scanning |
| M6 / v1.0.0 | Qualified operator-controlled subsystem | review actual tests, protection, maintenance and operational limits |

Backlog: M1-01 fake transport/clock and parser; M1-02 sweep session model; M1-03 impedance math and export; M1-04 interlock simulation and tests; M2-01 bridge inventory and reset effects; M3-01 known-load isolated manual measurements; M4-01 calibration, plots and baseline comparisons; M5-01 independent switching/protection review; M6-01 evidence signoff. Every milestone requires reproducible results, requirement/test mapping, commit and open decisions. Stop at gate; no dates or field readiness promised.

## Status — 2026-12-07

Each row's original gate above stands as written. This records where each milestone is against it.

| Milestone | Where it stands | Evidence |
|---|---|---|
| M0 | Done. | The design baseline is on `main`. |
| M1 | **Done.** T01–T20 pass offline, alongside the serial adapter, kiosk and standing-approval suites (166 tests). | VERIFICATION.md, "M1 host results" and "Standing approval and post-sweep `off`" |
| M2 | **Done, with deviations from its gate.** The Uno inventory is done (B01). The installed program was read back, and it was an HX711 load-cell program, not a bridge. *Superseded 2026-12-07:* the gate's "no reflash" was overridden by Alex's ruling, and the Uno now runs RigExpert's stock repeater. The host baud of 38400 8N1 is measured. The serial adapter is built. USB reset behaviour is still unverified (inferred from DTR only). | BENCH_RECORD BR-2026-12-07-01, -02; DECISIONS "D01/D02/D03 update", "Host tool and serial adapter" |
| M3 | **In progress. Its gate is not met.** Identification passes (B02). Three sweeps went into the owner-reported dummy load: B03 (`frx2`), B04-off (`frx2`, then `off`) and the first real kiosk sweep (`frx50`). Each returned N+1 records followed by `OK`. **Not met:** independent RF-off evidence (B04 WAIVED BY OWNER; `off` → `OK` shows acceptance only), and known reference loads (the load is the owner's report and reads about 57–59 ohm). | BR-2026-12-07-02 to -05; DECISIONS D05, "Rulings A and B" |
| M4 | Not started. The readings are uncalibrated. | CAPABILITY_SURVEY ND-14 |
| M5 | Not started. Antenna use is excluded by Ruling A and by Ruling C ("never an antenna or transmitter path"). | DECISIONS "Rulings A and B", "Ruling C" |
| M6 | Not started. | — |

Not on the original roadmap: the kiosk `sweep` command under Alex's standing Ruling A, which allows
bench, dummy-load sweeps triggered by a person, one per click (DECISIONS "Rulings A and B",
host/README.md). Ruling C widens it to bench sweeps into an open, a short, a 50 Ω load, or a coax
open or terminated in a resistor, named with `--fixture` (DECISIONS "Ruling C").

> *Updated 2026-12-07 by Ruling C. The M5 row read: "Not started. Antenna use is excluded by Ruling
> A.", citing DECISIONS "Rulings A and B". The paragraph above ended at "host/README.md)." before
> the Ruling C sentence was added.*
