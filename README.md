# Greybeard AA-30.ZERO controller

Design baseline, 2026-12-03. Original RigExpert AA-30.ZERO (not ZERO II), currently connected to an Arduino Uno running installed serial passthrough firmware, as reported by owner. Preserve that firmware. Ubuntu host-first design; no additional MCU required for the native interface. Optional independent safety hardware is a separate project gate.

The analyzer is an active, low-level RF source and impedance instrument, not a high-power inline wattmeter. No live connection, analyzer sweep, station integration, firmware upload or wiring approved in M1. Default intended use is an isolated bench measurement fixture; future shared-antenna use requires qualified hardware isolation and independent transmit inhibit.

Read [AGENTS](AGENTS.md), [HANDOFF](HANDOFF.md), [requirements](docs/SPECIFICATION.md), [hardware](docs/HARDWARE.md), [native protocol](docs/NATIVE_PROTOCOL.md), [supervisor protocol](docs/PROTOCOL.md), [integration](docs/INTEGRATION.md), [roadmap](docs/ROADMAP.md), [verification](docs/VERIFICATION.md), [risks](docs/RISKS.md), [decisions](docs/DECISIONS.md), [references](docs/REFERENCES.md), and [bench template](docs/BENCH_RECORD.md).

Status 2026-12-07: the M1 host model and kiosk tool are on branch feat/m1-host-tool, and T01–T20 pass offline ([verification](docs/VERIFICATION.md), [host](host/README.md)). The bench results are in [BENCH_RECORD](docs/BENCH_RECORD.md). The real serial adapter has not run against hardware. Public-repository-safe: no station identifiers, channel plans, private sweep records, or third-party firmware. License pending owner selection.
