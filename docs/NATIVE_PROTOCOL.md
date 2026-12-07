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

## Observed on this unit — 2026-12-07, firmware 150

> *Superseded 2026-12-07: "Do not send commands to real device in M1" and "Case behavior, echo,
> whitespace, firmware string and completion require owner-approved isolated characterization",
> above. Those exchanges have now run under Alex's rulings. The results below come from
> BENCH_RECORD, observed through the stock Uno repeater at 38400 8N1. "No documented stop command
> in cited source" still holds for the ZERO pages. The family protocol page documents `OFF`
> (CAPABILITY_SURVEY §3.1).*

| Sent | Reply observed | Times seen | Record |
|---|---|---|---|
| `ver\r\n` | `AA-30 ZERO 150\r\n`, about 20 ms after the send | 4 | BR-2026-12-07-02, -03, -04, -05 |
| `fq<Hz>\r\n` | `OK\r\n`, about 20 ms | 3 | BR-2026-12-07-03, -04, -05 |
| `sw<Hz>\r\n` | `OK\r\n`, about 10–20 ms | 3 | BR-2026-12-07-03, -04, -05 |
| `frx2\r\n` | 3 records (N+1, endpoints inclusive), then `OK\r\n` | 2 | BR-2026-12-07-03, -04 |
| `frx50\r\n` | 51 records (N+1), then `OK\r\n`, 3.94 s in all | 1 | BR-2026-12-07-05 |
| `off\r\n`, after a COMPLETE sweep | `OK\r\n`, about 10–20 ms | 2 | BR-2026-12-07-04, -05 |

- **Count and completion:** `frx<N>` returns N+1 records at centre − span/2 + k·span/N for
  k = 0..N, followed by a trailing `OK`. This settles N against N+1 for firmware 150; the WB9RAA
  "frx3 returns 3 lines" note does not hold here (CAPABILITY_SURVEY §3.3, §8).
- **Records:** `MHz,R,X`, for example `14.000000,58.825234,-1.480794`, CRLF-terminated, with MHz to
  six decimals. They arrive in arbitrary chunks; one chunk split a record after `14`
  (BR-2026-12-07-04).
- **Case:** lowercase commands are accepted.
- **Echo:** none. Commands are not echoed.
- **Line ending:** commands were sent with CRLF and accepted. Replies end with CRLF.
- **`ON`:** never sent. Sweeps return data without it (CAPABILITY_SURVEY §3.2).
- **`OK` to `off`** shows the command was accepted. It is not evidence that RF stopped (DECISIONS
  D05). The trailing `OK` after records is not RF-off evidence either.
- **Not observed:** `ERROR`, `nan`, zero span, timeouts on the device, the largest workable N, and
  any byte sent during a sweep (CAPABILITY_SURVEY ND-03 to ND-05).
