# Risk register

| ID | Hazard | Mitigation/gate |
|---|---|---|
| R01 | PA or exciter RF damages analyzer | physically isolated initial fixture; independent rated protection for future sharing |
| R02 | Unverified isolation/relay weld/power loss | hardware failure-mode analysis and route feedback; no software-only interlock |
| R03 | FRX generates RF unexpectedly | explicit manual approval, bounded isolated scope; no startup sweep |
| R04 | No verified stop behavior | keep inhibit, quarantine; independent RF-off evidence |
| R05 | Uno reset or firmware loss | preserve installed bridge; verify USB/DTR behavior; no flash |
| R06 | TTL/RS232 or 5 V power mismatch | identify wiring/board, supply and levels; no assumed converter |
| R07 | N vs N+1 and old/partial data | verified profile, strict parser and completion state |
| R08 | Misleading derived SWR/accuracy | validity, calibration plane, uncertainty and range flags |
| R09 | Low-level match mistaken for high-power qualification | diagnostic-only output, separate PA/tuner validation |
| R10 | RF exposure, static/lightning or external transmitters | qualified isolation and installation review |
| R11 | Private station data or unintended scheduled operation | synthetic fixtures only, no automation, private logs outside Git |

All open until evidence recorded; critical RF protection blocks shared-antenna work. No hardware test results yet.
