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
