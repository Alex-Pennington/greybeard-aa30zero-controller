# Station integration — proposal only

Companions: greybeard-sg500-controller, greybeard-sg235-controller, greybeard-atauto-controller and greybeard-ale. Analyzer is a diagnostic instrument, not an inline PA monitor or tuner. Prefer isolated bench use first. No station repo changes or actual RF route changes authorized. The SG-235 and AT-AUTO are alternative paths unless independently specified otherwise.

Conceptual modes: STATION (analyzer physically isolated, no analyzer permission); ISOLATED_TEST (main transmit path physically inhibited and analyzer isolated from all transmitters, explicit manual test only); TRANSITION/UNKNOWN (both permissions denied). This is an abstract contract, not a switch schematic. Analyzer cannot grant transmitter permission; it reports diagnostic results only. One authoritative independent inhibit, verified route feedback and external RF status, safety design reviewed separately. Loss of peer, route feedback or power must not expose analyzer to transmitter RF. Treat any sweep interruption as unknown RF-source state; keep station inhibited until verified safe. No automatic schedule, scans, frequency hopping or match memory population. Measurement plane and antenna configuration generation must match before comparing results. Low-level impedance/SWR does not establish power handling or operational match. SG-500 and tuner readiness rules remain intact; no changes to their profiles. Optional future read-only dashboard/export with owner approval. Joint acceptance requires rated isolation hardware, validated safe input exposure limit, fault analysis and qualified manual tests, not software alone.

## Kiosk call — status 2026-12-07, bench only

> *Note 2026-12-07: "Prefer isolated bench use first", above, is where things stand. Nothing else in
> this proposal has been built.*

- greybeard-ale-public's engineering kiosk is meant to call this repo's `sweep` command, one
  process per operator click. The call, the output schema and the exit codes are in
  [host/README.md](../host/README.md), "Calling it from greybeard-ale-public". Nothing has been
  built in greybeard-ale-public, and no companion repo has been changed.
- The approved use is Alex's Ruling A, widened by Ruling C. Ruling A: "Any sweep a person triggers
  from the kiosk is approved while the analyzer sits on the bench into a dummy load. One sweep per
  click: no schedule, no loop, no retry. Antenna use stays out." (DECISIONS "Rulings A and B").
  Ruling C: "Standing approval also covers kiosk sweeps into an open, a short, a 50 Ω load, or a coax with no far-end connection or with a resistor on it. Still bench only, one sweep per click, never an antenna or transmitter path." (DECISIONS "Ruling C"). Ruling C applies only when the standing
  file is in the Ruling C form. The kiosk passes `--fixture` with what the operator says is on the
  port (default `dummy-load`); it is a label, and software cannot verify it.
  > *Superseded 2026-12-07 by Ruling C. This item read: "The approved use is Alex's Ruling A only:
  > "Any sweep a person triggers from the kiosk is approved while the analyzer sits on the bench
  > into a dummy load. One sweep per click: no schedule, no loop, no retry. Antenna use stays
  > out." (DECISIONS "Rulings A and B")."*
- So the kiosk path is the bench case: the analyzer is not on any station antenna, and the modes
  STATION, ISOLATED_TEST and TRANSITION above are not implemented. A result carries
  `transmitter_permission: false` and grants nothing to SG-500, SG-235, AT-AUTO or greybeard-ale.
- The first real kiosk sweep ran on the bench on 2026-12-07 (BENCH_RECORD BR-2026-12-07-05).
