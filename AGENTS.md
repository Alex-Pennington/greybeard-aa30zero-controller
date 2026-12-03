# Standing instructions

- Read HANDOFF and all docs before coding. Work on feature branch from main; M1 only unless explicitly authorized. Trace requirements to tests, record decisions, actual results, commands, limitations and SHA. No merge/release/deploy without approval.
- M1 is offline host simulation only. No actual USB/serial ports, hardware enumeration, GPIO, network services, radio stations, amplifier, tuners, test stand, or RF. Never flash the installed Uno bridge or analyzer. Use synthetic impedance fixtures and fake monotonic clock.
- Treat FRX as active RF generation, never a read-only operation. No periodic scans, automatic antenna switching, tuning, keying, retries of sweeps, or station control. Never assume a serial disconnect stops RF. No guessed stop command.
- Analyzer must never be exposed to transmitter power. Software alone cannot establish isolation. Unknown/stale/contradictory route, inhibit, power or RF evidence denies a measurement. No physical connection or active test without separate owner approval and independent safety review.
- Preserve native raw records, units, reference impedance, validity, context, source and calibration. Reject malformed/nonfinite/out-of-range values, do not clamp readings or invent missing records. No fabricated test results.
- Keep private antenna profiles, frequency lists, raw field logs and identifying data out of Git. Do not edit companion repositories. Use minimal dependencies and bounded data structures.
