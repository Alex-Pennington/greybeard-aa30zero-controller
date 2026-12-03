# Host supervision protocol v1 — mock only

ASCII JSON lines on stdin/stdout; max 512 bytes request excluding newline; explicit v:1, nonnegative integer id, op, boot_id for session-bound commands. Response v,id,ok,state,reason,boot_id,simulation:true. Reject malformed, duplicate keys, wrong types/unknown fields, oversized input and unsupported ops. Same ID/same payload returns cached result without repeating a sweep; conflicting ID or older-than-cache rejected. Bounded cache. No network/serial transport. Events and sensor injection in-process test API only.

| Operation | Fields | Effect |
|---|---|---|
| hello/status | none | identity/capabilities, snapshot |
| heartbeat | boot_id | liveness only |
| configure | boot_id,center_hz,span_hz,points_arg,reference_ohm | validate synthetic profile/settings |
| measure | boot_id | explicit synthetic sweep request, gated |
| cancel | boot_id | abandon/quarantine current transaction; does not imply RF off |
| acknowledge | boot_id | safe explicit fault clear, DISARMED |
| export | boot_id | bounded completed/partial synthetic dataset via approved local output path or stream |

Status includes requested settings, ACKs, observation validity/age, profile ID, context generation, sweep ID, received/expected counts, completion, fault, measurement permission, independently observed inhibit/route/RF state. Keep raw and derived records separate. Reasons: OK, BAD_FRAME, BAD_STATE, BAD_RANGE, UNKNOWN_PROFILE, INTERLOCK_OPEN, RF_UNKNOWN, ROUTE_UNKNOWN, BAD_RECORD, ACK_MISMATCH, TIMEOUT, COUNT_MISMATCH, SESSION_LOST, REPLAY, FAULT_LATCHED. No RF command other than fixture-only simulated FRX. Export CSV fields frequency_hz, raw_frequency_mhz, resistance_ohm, reactance_ohm, reference_ohm, z_mag_ohm, phase_deg, gamma_mag, swr, return_loss_db, validity, reason; metadata contains schema, sweep/session ID, time, profile, simulated flag, completion, counts, calibration/plane/context, reference impedance. Undefined values null/blank with explicit status. No real private data in fixtures.
