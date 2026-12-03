# Native serial protocol — evidence and synthetic fixtures

S2 documents UART commands and CRLF examples. Original device, not ZERO II. Native 38400 baud; host bridge settings unverified. Examples use uppercase commands although table uses lowercase. Case behavior, echo, whitespace, firmware string and completion require owner-approved isolated characterization. Do not send commands to real device in M1.

| Command | Expected documented response | Classification |
|---|---|---|
| ver | AA-30 ZERO XXX | identification |
| fq<integer Hz> | OK | set sweep center |
| sw<integer Hz> | OK | set total sweep span |
| frx<N> | CSV frequency MHz,R ohms,X ohms | ACTIVE RF sweep |

CRLF request/record examples. Table says N measurements; manufacturer FRX10 example emits 11 inclusive points. Model explicit N and N+1 fixture variants; do not auto-detect and promote to verified firmware. No documented stop command in cited source. No assumed end marker, zero-span behavior, sample ceiling, ACK to FRX or RF-off response. Validate sequence and endpoint count according to selected profile; a quiet interval alone is not verified end-of-RF. Firmware identity cannot establish safety by itself.

Synthetic example only: FQ1000000 / SW200000 / FRX2, N+1 profile returns 0.900000,50.0,0.0; 1.000000,75.0,-10.0; 1.100000,25.0,10.0 (each newline terminated). Mock N profile has two endpoints. Preserve native MHz string; convert using Decimal to integer Hz only when exact, reject excessive precision/nonfinite values and overflow. R/X finite within documented bounds, preserve signed reactance. Require exactly three fields; no locale guessing. Bound line length (candidate simulation 256 bytes), total points (candidate 1001), transaction deadline and inter-record deadline. Profile may specify tighter test limits; these are not documented device maxima. Reject unsolicited data, extra lines, ACK mismatch and malformed records; never silently fill gaps. Serial sessions lack IDs: one outstanding transaction, quarantine on failure, no automatic retry; old records after reconnect must not be attributed to a new sweep. Real reconnect/recovery method TBD.
