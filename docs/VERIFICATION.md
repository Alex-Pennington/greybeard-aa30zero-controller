# Verification plan

Host-only synthetic acceptance. Use fake clock, independent mock safety inputs and byte transport, not command echoes as feedback. No real RF or ports.

| ID | Test | Req AA- |
|---|---|---|
| T01 | boot/reboot/disconnect, unknown profile: permission denied | 01–03 |
| T02 | identification never generates FRX or auto sweep | 02,04 |
| T03 | center/span bounds, overflow, negative and odd spans | 05,06 |
| T04 | invalid or absent route/inhibit/RF evidence denies sweep | 07,08 |
| T05 | FQ/SW ACK missing/wrong/out of order; FRX not sent | 09 |
| T06 | chunked CRLF records, split bytes, bounded buffer | 06,10 |
| T07 | malformed/extra fields, NaN/inf, negative R, excessive X/frequency | 10 |
| T08 | N and N+1 fixture profiles, correct endpoints | 11,12 |
| T09 | unknown profile, extra/missing/duplicate/out-of-order points | 11,12 |
| T10 | timeout/cancel/disconnect preserves partial set only | 13,14 |
| T11 | late old-session records rejected; no automatic retry | 09,12,19 |
| T12 | 50-ohm perfect match, SWR=1, infinite RL explicit | 15 |
| T13 | 100-ohm resistive vs 50 ohm, SWR=2; reactive analytic reference | 15 |
| T14 | zero resistance/open-limit/invalid Z and reference, no clipping | 15 |
| T15 | calibrated vs uncalibrated metadata and alternate reference | 16,17 |
| T16 | CSV/JSON roundtrip with partial/invalid/simulated flags | 13,17 |
| T17 | fault during sweep removes permission, keeps station inhibited; no assumed RF off | 08,14,20 |
| T18 | protocol malformed/oversize/replay/heartbeat/session loss | 06,09,19 |
| T19 | fixed-seed event sequences; all invariants after each event | 01–14,19 |
| T20 | diagnostic result never grants transmitter permission or changes companions | 18,20–22 |

Physical gates (not authorized by this plan): B01 inventory Uno and analyzer, preserve firmware; B02 isolated power/serial and reset characterization; B03 passive load fixture, no transmitter connected, explicit owner approval for RF measurement; B04 verify count/timeout/completion and independent RF-off evidence; B05 known-load calibration/repeatability and uncertainty; B06 future shared-antenna isolation and independent hardware inhibit qualified with appropriate non-destructive tests; B07 integration and final qualified review. Record actual PASS/FAIL/BLOCKED/NOT RUN. M1 cannot certify physical safety. Never expose analyzer to high power to test protection.
