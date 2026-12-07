# System requirements — draft 0.1

Evidence: D manufacturer documentation; O owner report; P proposed requirement; M actual measurement (none); U unknown. All requirements below are P. Initial system is Ubuntu host -> existing Uno passthrough -> AA-30.ZERO -> isolated test load. No antenna sharing, radio control, RF switch implementation or live serial access in M1.

| ID | Requirement |
|---|---|
| AA-01 | Abstract clock, transport, safety observations and storage; mock only in M1. |
| AA-02 | Preserve existing Uno and AA-30.ZERO firmware; no flash, automatic reset or discovery. |
| AA-03 | Boot, reset, disconnect and unknown profile deny measurement permission. |
| AA-04 | Treat identification separately from RF-producing FRX; no implicit sweep on connection. |
| AA-05 | Validate integer Hz center/span and endpoints against 60,000–30,000,000 Hz inclusive; reject ambiguous half-Hz endpoints unless explicitly supported. |
| AA-06 | Bound records, input lines, sample count and time; synthetic limits configurable and not assumed hardware maxima. |
| AA-07 | Require explicit operator request and independently observed safe isolated route, transmitter inhibit and no external RF before synthetic sweep permission. |
| AA-08 | Any stale/invalid interlock, route mismatch, unexpected RF or link failure latches fault; never rely on software to protect analyzer input. |
| AA-09 | One transaction outstanding; require FQ/SW acknowledgments and current session before FRX. No automatic sweep retry. |
| AA-10 | Strict parser accepts finite frequency MHz, R/X ohms; preserves raw fields, rejects malformed, nonfinite and invalid ranges. |
| AA-11 | Distinguish N vs N+1 sample semantics by explicit tested firmware profile; unknown count/completion remains incomplete. |
| AA-12 | Track monotonic frequency sequence and endpoints with explicit tolerance; reject duplicates, cross-session data, unexpected lines and count overrun. |
| AA-13 | Preserve partial data as incomplete and quarantined on timeout, cancel or disconnect. No synthetic replacement values. |
| AA-14 | No assumed FRX abort command or RF-off confirmation from timeout, USB disconnect or completed data. Maintain inhibit until independently safe. |
| AA-15 | Derive complex impedance, magnitude, phase, reflection coefficient, SWR and return loss using explicit positive reference impedance; invalid/undefined results flagged. |
| AA-16 | Calibration and measurement plane, adapters, environmental context, firmware and uncertainty recorded; no invented accuracy. |
| AA-17 | Export bounded raw/derived CSV plus metadata JSON, completion and validity flags, simulated/real provenance; no station records in Git. |
| AA-18 | Keep historical comparisons/Smith charts separate from operational permission; low-power measurements do not certify high-power matching. |
| AA-19 | No auto rearm, restart, route transfer or analyzer sweep after reboot, timeout or fault; explicit safe acknowledgement only. |
| AA-20 | Independent hardware protection, approved isolation and manual bench signoff required before shared-antenna use; no high-power inline connection. |
| AA-21 | No RF payload recording, live stations, automatic sounding or unattended measurement in M1. |
| AA-22 | Keep scanner/antenna analyzer independent of SG-500, SG-235, AT-AUTO permission logic; no companion modification without separate review. |

## Model
DISARMED (default), IDENTIFY (mock passive command), CONFIGURE (mock settings), READY (profile and safe fixture valid; no sweep yet), MEASURING (explicit synthetic request, bounded transaction), COMPLETE (validated record set), STOPPING (inhibit retained, RF state unknown until independent evidence), FAULT (latched). Never return from FAULT to READY automatically; acknowledgment returns DISARMED. Event order: fault/inhibit > stop > session/context changes > operator request > measurements. Unknown is not false. Measurement completion is not proof of RF absence.

## Math
Z=R+jX; |Z|=hypot(R,X); phase=atan2(X,R); Gamma=(Z-Z0)/(Z+Z0); SWR=(1+|Gamma|)/(1-|Gamma|) for |Gamma|<1; return loss=-20 log10(|Gamma|). At perfect match return loss is infinite (represent explicitly, not JSON Infinity); at |Gamma|=1 SWR infinite; invalid/passivity violations flagged, not clamped. Reference impedance 25/50/75/100 ohms documented; default synthetic 50, no hardware configuration inferred. Derived SWR outside published 1–100 range labelled beyond specified range. Measurement uncertainty and plane matter. Resonance is a reactance zero crossing, not necessarily low SWR; bandwidth must identify threshold and sampled bounds. Cable fault distance deferred pending calibrated frequency sampling and velocity factor evidence.

## Notes where this draft is now contradicted — 2026-12-07

> *Superseded 2026-12-07, evidence classes, line 3: "M actual measurement (none)". Measurements
> exist (BENCH_RECORD BR-2026-12-07-02 to -05). "Ubuntu host -> existing Uno passthrough" no
> longer describes the chain: the Uno held an HX711 program and now runs RigExpert's stock
> repeater (BR-2026-12-07-02). "No ... live serial access in M1" is superseded for the kiosk host
> tool (DECISIONS "Host tool and serial adapter").*

> *Superseded 2026-12-07, AA-02 ("no flash"): overridden for the Uno, for RigExpert's stock
> repeater only, by Alex's ruling (DECISIONS "D01 update", "D01/D02/D03 update"). It still holds
> for the analyzer: firmware stays on 1.5 by Alex's ruling (DECISIONS "Analyzer firmware ruling").*

> *Superseded 2026-12-07, AA-07 and AA-14: overridden for the single B03 sweep (DECISIONS "B03
> override"). The kiosk's real `sweep` path does not read independent route, inhibit or RF
> observations at all. It runs on Alex's Ruling A or a per-run token, whose attestations record
> the owner's word and not an observation (DECISIONS "Host tool and serial adapter", "Rulings A
> and B"). For standing kiosk sweeps on the bench into the dummy load, the
> coordinator reads Ruling A as standing in for AA-07's independent evidence, with the standing
> file's attestation as the unverified evidence basis (DECISIONS "Scope of Ruling A"). That is a
> reading, not Alex's words. The reading does not address per-run token sweeps.*

> *Updated 2026-12-07, AA-07: Ruling C widens the standing approval to the bench standards and bench
> coax (DECISIONS "Ruling C"). The coordinator reads Ruling C the same way as Ruling A: for that
> scope it stands in for AA-07's independent evidence, with the standing file's attestation and
> the operator's `--fixture` label as the unverified evidence basis (DECISIONS "Scope of Ruling
> C"). That is a reading, not Alex's words. The note above is kept as written.*

> *Superseded 2026-12-07, AA-11: firmware 150 has a tested profile, `aa30zero-fw150-bench`: N+1
> records followed by `OK` (BR-2026-12-07-03 to -05). The profile remains
> `hardware_verified: false`.*

> *Note 2026-12-07, AA-14: still holds. The tool sends `off` after a COMPLETE sweep under Ruling B,
> and records the `OK` reply without treating it as RF-off confirmation (`rf_off_verified` is
> always false).*
