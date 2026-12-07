# Offline analysis of saved sweeps

Status: host software, offline only. Nothing here opens a port, starts a sweep, sends a byte to the Uno or the analyzer, or writes a file. Each analysis reads sweep files a person already saved and prints one JSON object. A result is diagnostic only: it never grants transmitter permission and does not certify high-power matching (SPECIFICATION AA-18).

The analyses are the host-only uses that `docs/CAPABILITY_SURVEY.md` §5 rates documented or community-proven, in its §10 order of value. Reference numbers in brackets are the survey's, repeated at the end of this file. Where a formula comes from standard line or circuit theory and not from a survey source, the text says "inference", as the survey itself does.

Code: `host/greybeard_aa30zero/` modules `sweepdata`, `calibration`, `impedance`, `channels`, `baseline`, `cable`, `tdr`, `synth` and `analysis_cli`. Standard library only. Tests: AN01 to AN07 (`docs/VERIFICATION.md`).

## 0. Inputs, outputs and the CLI

```
cd host
python3 -m greybeard_aa30zero analyze <analysis> [options]
```

| Analysis | Use | Section |
|---|---|---|
| `cal-build` | U04 error terms from open, short and load sweeps | 1 |
| `metrics` | U01/U03 per-point table, minimum SWR, resonance, SWR bandwidth (`--cal` to correct) | 2 |
| `channels-plan`, `channels-eval` | U02 per-channel requests and results | 3 |
| `baseline-save`, `baseline-compare` | U05 | 4 |
| `cable`, `z0` | U06, U08, U09 | 5 |
| `tdr`, `tdr-plan` | U10 | 6 |
| `synth` | labelled synthetic sweeps for tests and these examples | 7 |

**Accepted sweep files:**
- the kiosk `sweep` JSON (`greybeard-aa30zero/kiosk-sweep/1`);
- the export CSV (the `--csv` text, `export.CSV_FIELDS`);
- a `synth` file (`greybeard-aa30zero/synthetic-sweep/1`).

**Every record is re-parsed** with the strict native parser (`records.parse_record`), so a value the sweep path would have refused is refused here too. The loader also refuses:
- a sweep that is not `COMPLETE`, or is quarantined;
- NaN or Infinity in the JSON;
- frequencies that are not strictly increasing;
- more than 1001 points, or a file over 32 MiB.

**Output envelope** (`greybeard-aa30zero/analysis/1`):
- `status` and `reason`;
- `offline: true`, `frx_sent: false`, `transmitter_permission: false`;
- `simulated`;
- `inputs`, with each file's sha256, format, profile, completion, calibration and UTC time;
- `calibration` (`CALIBRATED` with the file's summary, or `UNCALIBRATED`);
- `result`.

`cal-build`, `baseline-save` and `synth` print their own document instead. Save it with a shell redirect; the tool writes no file.

**Exit codes:**
- 0: OK.
- 1: REFUSED, with the reason in the JSON. For example `FREQUENCY_NOT_COVERED`, `SINGULAR_CALIBRATION`, `INPUT_NOT_COMPLETE`, `MIXED_PROVENANCE`.
- 2: usage error.

**Privacy:** sweeps of real antennas, calibration files from the station and channel lists are private station data and stay out of Git (`AGENTS.md`:8; CAPABILITY_SURVEY U02, U05).

## 1. U04: one-port SOL calibration

**Evidence.** AntScope2 applies an open-short-load correction [18, `calibration.cpp:394`]. A Swift client measured a 50 ohm load as 47.4-48.2 ohm uncalibrated and 49.2-50.0 ohm calibrated on a ZERO [20]. A Python client does the same correction [23]. Rating: community-proven (CAPABILITY_SURVEY U04).

**Model.** This is the three-term error model the survey names (CAPABILITY_SURVEY U04).
- Gm is the raw reflection coefficient. Ga is the actual one at the reference plane.
- `Gm = e00 + e01e10 Ga / (1 - e11 Ga)`
- Rearranged with `D = e00 e11 - e01e10`, it is linear in the unknowns (inference, algebra): `e00 + (Ga Gm) e11 - Ga D = Gm`
- Three standards of known Ga give a 3×3 complex system at each frequency. It is solved by Cramer's rule.
- The correction is `Ga = (Gm - e00) / (e01e10 + e11 (Gm - e00))`.

**Standards.**
- Ideal open (Ga = +1) and ideal short (Ga = -1).
- A load, either ideal (R = the reference) or a resistor of stated value given with `--load-ohm`. Its Ga is `(R - Z0)/(R + Z0)`.
- No open capacitance, short inductance or offset delay is modelled.

**Raw Gm.** It comes from the analyzer's R and X against `raw_reference_ohm` (50). Any positive value gives the same corrected result, because the map from Z to Gamma is bilinear and the error model absorbs it (inference from the algebra; AN01 checks it with 75 ohm). The analyzer's own reference impedance is NOT DETERMINABLE (BENCH_RECORD BR-2026-12-07-03).

**Rules.**
- The three standard sweeps must have identical integer-Hz grids, or the build is refused (`FREQUENCY_MISMATCH`).
- A DUT is corrected only when every one of its frequencies is in the calibration exactly. One uncovered point refuses the whole DUT (`FREQUENCY_NOT_COVERED`). Nothing is interpolated or extrapolated.
- A DUT on a subset of the calibration grid is accepted.
- Standards and DUT must share simulated/real provenance and profile, and none may already be calibrated (`MIXED_PROVENANCE`, `BAD_INPUT`).
- A near-singular system is refused with `SINGULAR_CALIBRATION`. That covers two of these cases:
  - |det| ≤ 1e-9 × the product of the row norms, as when every standard reads alike, for example with the lead disconnected;
  - |e01e10| ≤ 1e-9, as when the load reads like the open.
- A corrected |Gamma| > 1 is reported with `PASSIVITY_VIOLATION`. It is never pulled back inside the unit circle, because that "hides a failed sample" [20], and AGENTS.md forbids clamping.

**Calibration file** (`greybeard-aa30zero/sol-calibration/1`) carries:
- `created_utc`, `reference_plane` (required, in the operator's words), `reference_ohm` and `raw_reference_ohm`;
- `standards`, with the model and the Gamma used;
- `sources`: each standard sweep's file, sha256, format, simulated flag, profile, UTC time and grid;
- `simulated`, `profile_id`, `frequencies_hz`;
- `terms`: e00, e11 and e01e10 per frequency, as `[re, im]`;
- `limits`.

**Example**, verified on the synthetic fixture: injected error terms on the kiosk grid of 60 kHz to 30 MHz with `frx50`. The DUT is 30 ohm + 0.25 uH + 400 pF, resonant at 15.915494 MHz.

```
for k in open short load dut; do
  python3 -m greybeard_aa30zero analyze synth --kind sol-$k --center-hz 15030000 \
      --span-hz 29940000 --points 50 > sol-$k.json; done
python3 -m greybeard_aa30zero analyze cal-build --open sol-open.json --short sol-short.json \
    --load sol-load.json --plane "synthetic: end of test lead" > cal.json
python3 -m greybeard_aa30zero analyze metrics --input sol-dut.json --cal cal.json
```

Output (selected fields):

```
calibration.status = "CALIBRATED"
result.summary.resonances.0.frequency_hz = 15918303.668489138
result.summary.resonances.0.r_ohm = 30.000000312564715
```

The same DUT file without `--cal`:

```
calibration.status = "UNCALIBRATED"
result.summary.resonances.0.frequency_hz = 15003262.11086702
result.summary.resonances.0.r_ohm = 35.43741613620044
```

`terms.0` of `cal.json` recovers the injected terms at 60 kHz: e00 = 0.040000 - j0.0000057, e11 = 0.080000 - j0.000030, e01e10 = 0.850000 - j0.00064. Across the grid the recovery error is about 2e-8. That limit comes from the 6-decimal record format (AN01).

Applying `cal.json` to the B03 replay is refused: `MIXED_PROVENANCE`, because the profile is `synthetic` and not `aa30zero-fw150-bench`. On a matching profile with a different grid the refusal would be `FREQUENCY_NOT_COVERED`.

**Limits.**
- Valid only for the same analyzer, lead, adapters and plane, at the listed frequencies.
- Accuracy equals the accuracy of the standards. With an ideal-load assumption, a load's error goes straight into every result.
- Whether firmware 150 reports an open standard within the published R ≤ 10000 ohm and |X| ≤ 10000 ohm is NOT DETERMINABLE. If it does not, the kiosk parser refuses the record, the sweep is INVALID, and it cannot be used as a standard. How [20] handled this is not recorded in the survey.

## 2. U01/U03: per-point quantities and summaries

**Evidence.** U01 is documented [3], [12], [17]. U03 is community-proven: series-to-parallel conversion [23], series and parallel R and X from the vendor library [10], and Smith charts [18], [20].

**Formulas**, with Z0 the reference (SPECIFICATION Math; CAPABILITY_SURVEY U03, U13):

| Output | Formula |
|---|---|
| `gamma_re`, `gamma_im` (Smith-chart point), `gamma_mag`, `gamma_angle_deg` | Gamma = (Z - Z0)/(Z + Z0) |
| `swr` | (1 + \|G\|)/(1 - \|G\|) for \|G\| < 1; `INFINITE` at 1; `UNDEFINED` and `PASSIVITY_VIOLATION` above 1 |
| `return_loss_db` | -20 log10 \|G\|; `INFINITE` (null) at a perfect match |
| `r_ohm`, `x_ohm`, `z_mag_ohm`, `phase_deg`, `r_norm`, `x_norm` | Z, and Z/Z0. From a calibrated Gamma, Z = Z0(1 + G)/(1 - G); `INFINITE` at G = 1 |
| `parallel.rp_ohm`, `parallel.xp_ohm` | Rp = (R² + X²)/R, Xp = (R² + X²)/X; `INFINITE` when R or X is 0 |
| `series_equivalent`, `parallel_equivalent` | L = X/(2πf) for X > 0; C = -1/(2πfX) for X < 0 (CAPABILITY_SURVEY U13) |

**Summaries:**
- `min_swr`: the sampled minimum. No interpolation, so its resolution is the step.
- `resonances`: X zero crossings, found by linear interpolation between adjacent samples. Each one carries:
  - `RISING` or `FALLING`;
  - the two bracketing samples and their X values;
  - R interpolated at the crossing.

  A resonance is a reactance zero crossing, not necessarily a low SWR (SPECIFICATION Math). For an RLC sweep with a 50 kHz step, the crossing lands within 1 kHz of the analytic f0 (AN02).
- `swr_bandwidth`: the contiguous runs with SWR at or below `--swr-threshold`. The default 2.0 follows the vendor-hosted sketch that lists points under SWR 2.0 [3]. Each run gives:
  - the sampled bounds;
  - edges interpolated linearly in SWR;
  - `AT_SWEEP_EDGE`, with `width_is_lower_bound: true`, when a run reaches the end of the sweep and its true edge was not observed.

**Example**, verified on the B03 replay. The records are BR-2026-12-07-03's, replayed through the mock.

```
python3 -m greybeard_aa30zero sweep --simulate --center-hz 14500000 --span-hz 1000000 \
    --points 2 --load b03-replay > b03.json
python3 -m greybeard_aa30zero analyze metrics --input b03.json
```

```
calibration.status = "UNCALIBRATED"
result.points.0.swr = 1.179175068707541
result.points.0.return_loss_db = 21.700290838972474
result.points.0.parallel.rp_ohm = 58.86250968462262
result.points.0.parallel.xp_ohm = -2338.340718577461
result.points.0.series_equivalent = {"farad": 7.67710445939791e-09, "henry": null, "kind": "C"}
result.summary.min_swr = {"frequency_hz": 14000000, "method": "sampled", "r_ohm": 58.825234, "swr": 1.179175068707541, "x_ohm": -1.480794}
result.summary.resonances = []
result.summary.swr_bandwidth.runs.0.width_is_lower_bound = true
```

SWR 1.179175 agrees with VERIFICATION A03. The same sweep saved as CSV gives the same SWR (`inputs.0.format = "csv"`).

**Not built:** L-network matching values (CAPABILITY_SURVEY U03). The survey marks them standard circuit theory with no source.

## 3. U02: per-channel planning and evaluation

**Evidence.** A narrow sweep per channel is the pattern of [24]. Records fall at `centre - span/2 + k·span/n`, so an even n puts one record exactly on the centre (CAPABILITY_SURVEY §3.3, from BR-2026-12-07-03). Rating: community-proven as a pattern.

**`channels-plan`** takes `--freq-hz` (comma-separated integer Hz) or `--channels FILE` (one integer Hz per line, with `#` comments), plus `--span-hz` and an even `--points` (default 2).
- The span must divide by the points, so that every record lands on an integer Hz.
- Each request is checked against the request bounds (`request.validate_request`). A channel whose span would leave 60 kHz-30 MHz is listed in `refused`. It is never shifted off-centre.
- The output gives each channel's expected frequencies and the index of the record on the channel.
- It prints sweep arguments with **no approval flag**. Ruling A covers the bench dummy load only ("Antenna use stays out", DECISIONS "Rulings A and B"), and a channel check is antenna use.
- It runs nothing. Each request is still one separate operator click, and no batch runner is built. Whether one operator action may run a whole channel list is an open question for Alex (CAPABILITY_SURVEY U02 "Fit").
- The smallest span firmware 150 accepts is NOT DETERMINABLE (ND-04). The only form run on this unit is `sw1000000`, `frx2`.

**`channels-eval`** takes saved sweeps (`--input`, repeatable), an optional `--cal` and an optional `--swr-limit`.
- A channel is matched only by an exact integer-Hz record.
- Each channel's status is `PASS`, `FAIL`, `MEASURED` (no limit given) or `NOT_MEASURED`. A missing channel is reported, never invented.
- When several files hold the channel, all of them are listed, `multiple` is true, and any failure fails the channel.

**Example**, verified on the B03 replay. The frequencies are illustrative, not a station list.

```
python3 -m greybeard_aa30zero analyze channels-plan --freq-hz 14500000,7000000 \
    --span-hz 1000000 --points 2
python3 -m greybeard_aa30zero analyze channels-eval --freq-hz 14500000,7000000 \
    --input b03.json --swr-limit 1.5
```

```
result.requests.0.expected_frequencies_hz = [6500000, 7000000, 7500000]
result.requests.0.kiosk_arguments = "sweep --center-hz 7000000 --span-hz 1000000 --points 2 --reference-ohm 50"
result.counts = {"NOT_MEASURED": 1, "PASS": 1}
result.channels.1.measurements.0.swr = 1.1809070404798125
```

## 4. U05: baselines

**Evidence.** Before-and-after comparison is listed as working in [19]; stored sweeps in [22]; Touchstone export in [18], [20]. Rating: community-proven.

**`baseline-save`** prints `greybeard-aa30zero/baseline/1`. It holds the label, the source's sha256 and provenance, and the verbatim native record lines. Nothing is resampled.

**`baseline-compare`** needs the identical integer-Hz grid and the same simulated/real provenance and profile. Per point it gives:
- `d_gamma` = |G_new - G_base|, the distance on the Smith chart;
- `d_gamma_mag`, `d_r_ohm`, `d_x_ohm`, `d_swr` and `d_return_loss_db` (null where either side is undefined).

`--tol-gamma` is required. `--tol-r`, `--tol-x` and `--tol-swr` add further flags. There is no default tolerance, because this unit's repeatability is NOT DETERMINABLE (ND-14). [20] reports about 1 percent in reflection magnitude on another unit; that is not a figure for this one.

**Example**, verified with the B03 replay as the baseline and the simulated 50 ohm load on the same grid as the new sweep:

```
python3 -m greybeard_aa30zero analyze baseline-save --input b03.json \
    --label "dummy load, B03 grid" > base.json
python3 -m greybeard_aa30zero sweep --simulate --center-hz 14500000 --span-hz 1000000 \
    --points 2 --load 50 > sim50.json
python3 -m greybeard_aa30zero analyze baseline-compare --baseline base.json \
    --input sim50.json --tol-gamma 0.02
```

```
result.summary = {"flagged_points": 3, "max_d_gamma": 0.08295036749480714, "points": 3, "verdict": "CHANGED"}
result.points.1.d_r_ohm = -8.91362800000001
result.points.1.flags = ["D_GAMMA"]
```

Comparing `b03.json` with its own baseline gives `max_d_gamma` 0.0 and `WITHIN_TOLERANCE`.

## 5. U06, U08, U09: cable length, velocity factor, loss, Z0

All three need a cable disconnected from everything else, swept on the bench.

**U06, length or VF.**
- **Source [7].** With the far end open, X crosses zero at odd quarter wavelengths; with it shorted, at half wavelengths. Rating: documented (family).
- **Which crossings.** Those are the low-impedance crossings, where X rises through zero. Falling crossings are listed in `high_z_crossings_hz` and not used (inference, line theory).
- **Mode numbers.** They come from the median spacing of the rising crossings.
- **Spacing fit.** `df` is a least-squares fit of f = m·df, with m = k + 1/2 for an open end and m = k for a short.
- **Length or VF.** `electrical_length_m = c/(2 df)`, with c = 299792458 m/s. `--vf` gives the length as VF·c/(2 df); `--length-m` gives VF = 2·l·df/c.
- **One crossing.** It is assumed to be the fundamental (`SINGLE_CROSSING_ASSUMED_FUNDAMENTAL`). If the sweep starts too high to have seen a lower mode, the flag `FUNDAMENTAL_NOT_VERIFIED` is added.
- **No rising crossing.** The cable is shorter than a quarter wave at the top frequency, and the run is refused (`NO_RESONANCE`).

**U08, loss.** This is standard line theory, an inference (CAPABILITY_SURVEY U08).
- With an open or short far end on a line matched to the reference, |G| = exp(-2αl). So the one-way loss is half the return loss: `L1 = -10 log10 |G|` dB, and dB/m when the length is known.
- On a cable whose Z0 differs from the reference, give `--line-ohm` to re-reference Gamma first. Without it the result is wrong; AN05 shows the error.
- A non-positive loss is flagged `NON_POSITIVE_LOSS`, not hidden.
- Use calibrated data where possible. Uncalibrated loss includes the analyzer's own error.

**U09, Z0.**
- **Open/short.** This is standard line theory, an inference, not a survey source.
  - Zoc = Z0 coth(γl) and Zsc = Z0 tanh(γl), so `Z0 = sqrt(Zoc·Zsc)` at every frequency.
  - `tanh(γl) = sqrt(Zsc/Zoc)` also gives the one-way loss as |Re atanh(·)| nepers.
  - The summary is the median over points with 0.1 ≤ |Zsc/Zoc| ≤ 10. That window keeps away from resonances, where one reading is near its range limit; the window itself is an inference.
- **Resistor method [7].** Terminate the cable in a non-inductive 50-100 ohm resistor and take `Z0 = sqrt(Rmax·Rmin)` from the sampled extremes.
  - Flags: `EXTREMES_NOT_BRACKETED` (fewer than two X crossings), and `TERMINATION_OUTSIDE_50_100_OHM`.
  - The sampled extremes can only understate the true spread.

**Example**, verified on synthetic lossy lines: 10 m, VF 0.66, Z0 50 ohm, 0.03 dB/m, kiosk grid at 200 points.

```
python3 -m greybeard_aa30zero analyze synth --kind line --center-hz 15030000 \
    --span-hz 29940000 --points 200 --line-ohm 50 --length-m 10 --vf 0.66 \
    --loss-db-per-m 0.03 --termination open > coax-open.json
python3 -m greybeard_aa30zero analyze cable --input coax-open.json --end open --vf 0.66
```

```
result.length.spacing_hz = 9893156.329535108
result.length.length_m = 9.999994728138388
result.length.low_z_crossings = [... 4946582.9 Hz, mode 1; 14839736.8 Hz, mode 3; 24732888.5 Hz, mode 5]
result.loss.summary.mean_one_way_loss_db = 0.3000000025815656
```

The same file with `--length-m 10` gives `velocity_factor = 0.6600003479430498`. `analyze z0 --open coax-open.json --short coax-short.json` gives `z0_re_ohm_median` 50.00000001 and `one_way_loss_db_median` 0.3000000. A 75 ohm line ending in 50 ohm, analysed with `--terminated ... --termination-ohm 50`, gives `z0_ohm` 75.0003 (Rmax 112.4999, Rmin 50.0005).

**Limit found while testing.** An open cable reads a very large |X| at low frequency. A 1 m open line at 60 kHz reads about -26 kilohm, beyond the published ±10000 ohm (CAPABILITY_SURVEY §2, [5]). The strict parser refuses such a record, so a real sweep of a short open cable from 60 kHz would come back INVALID. Start the sweep higher for short cables. What firmware 150 actually reports there is NOT DETERMINABLE.

## 6. U10: TDR and distance to fault

**Evidence and method.** AntScope2 computes a time-domain view from a frequency sweep: the reflection coefficient at 50 ohm, a window, a zero-padded inverse transform, a running sum for the step response, and an impedance profile [18, `measurements.cpp:3258-3410`]. A Swift client located a feedline end at 1.72 m against 1.747 m on a ZERO [20]. An AntScope2 fork reports distance and open-or-short as reliable, and the ohm figure as "a rough estimate" [19]. Rating: community-proven.

**Bandpass mode** works on any uniform grid (deviation ≤ 1 Hz).
- `|h(t)| = |Σ w_k G_k exp(j2πf_k t)| / Σ w_k`, computed by a radix-2 inverse FFT zero-padded to `min(next_pow2(8n), 4096)` points.
- One reflection of magnitude |G| peaks at about |G| at its round-trip delay.
- It gives distance only, not sign or impedance.

**Lowpass mode** needs a harmonic grid, f_k = k·df (start = step). `tdr-plan --points N` prints such a request; N may be at most 499, because the step must stay at or above 60 kHz.
- **DC rebuild.** DC is estimated from the two lowest points: magnitude linear in f, and phase linear in f snapped to 0 or π. This is flagged `DC_EXTRAPOLATED`, and `DC_PHASE_AMBIGUOUS` when the snap is unclear. It is an estimate, and the only extrapolation in this package.
- **Impulse and step.** The spectrum is made Hermitian with a half window, w(0) = 1, and inverse transformed to a real impulse response. The step response is its running sum.
- **Negative time.** The windowed impulse of a reflection at t = 0 spreads into negative time, which wraps to the end of the period. The sum therefore starts in the last 1/8 of the period, which is not reported.
- **Impedance profile.** `Z(t) = Z0 (1 + s)/(1 - s)`.

**Windows:** `rect`, `hann` (default) and `blackman`; [19] offers a choice of window. The null-to-null main lobe is 1, 2 and 3 times the rectangular width respectively. That is a standard DFT window property and an inference, not a survey source.

**Distance, resolution and range** (CAPABILITY_SURVEY U10; inference from the transform):
- Distance is `d = VF·c·t/2`. Without `--vf` the distances are electrical (`VF_NOT_GIVEN_DISTANCES_ELECTRICAL`).
- `resolution_m = VF·c/(2·span)`, where span is f_max - f_min (bandpass) or f_max (lowpass). The window widens it by `resolution_window_factor`. Every output carries the label **"low resolution: ~c*VF/(2*span)"**.
- `range_m = VF·c/(2·df)` without aliasing, reduced to 7/8 of that in lowpass.
- At a 30 MHz span and VF 0.66, the resolution is about 3.3 m and the range at 200 points is about 660 m. Two discontinuities closer than the resolution merge.
- On firmware 150 this says roughly how far down a long feedline a fault lies, not which connector.
- Whether firmware 150 completes sweeps of 200 points or more through the Uno bridge is NOT DETERMINABLE (ND-05). The kiosk has completed 51 points (BR-2026-12-07-05).

**Example, bandpass**, verified on synthetic data: an open 10 m line, VF 0.66, 0.03 dB/m.

```
python3 -m greybeard_aa30zero analyze tdr --input coax-open.json --vf 0.66 --no-trace
```

```
result.mode = "bandpass"
result.resolution_m = 3.3043256893787576
result.resolution_label = "low resolution: ~c*VF/(2*span)"
result.range_m = 660.8651378757515
result.peaks = [... {"distance_m": 10.003329723705223, "magnitude": 0.9332536832649914} ...]
```

The magnitude is 10^(-0.6/20) = 0.933, the two-way loss of 0.6 dB.

**Example, lowpass**, verified on synthetic data: a shorted 10 m line on the `tdr-plan --points 100` grid (centre 15148428 Hz, span 29702800 Hz).

```
python3 -m greybeard_aa30zero analyze tdr-plan --points 100
python3 -m greybeard_aa30zero analyze tdr --input coax-short-h.json --vf 0.66
```

```
result.mode = "lowpass"
result.dc_gamma = -0.9332543055132528
result.range_m = 291.43741414109104
result.flags = ["DC_EXTRAPOLATED"]
trace at 4.88 m: step -0.0018, impedance 49.83 ohm; at 14.96 m: step -0.9317, impedance 1.77 ohm
```

TDR on the 3-point B03 replay is refused: `EMPTY_INPUT`, "TDR needs at least 8 points".

## 7. Synthetic fixtures (`synth`)

`analyze synth` prints a sweep computed from a model, with `simulated: true`, `synthetic: true`, the model and its parameters, and the notice "SYNTHETIC: computed from a model. No device, no port, no RF." Its profile is `synthetic`, so the calibration and baseline checks refuse to mix it with a real sweep. It is the source of every non-B03 example above and of the AN tests.

Records are formatted like firmware 150's and pass the strict parser. A model that leaves the published R/X range is refused (`SYNTH_OUT_OF_RANGE`), not clamped.

Models:
- `rlc`;
- `line`: a lossy line, open, short or ending in a resistor, with frequency-independent loss;
- `sol-open`, `sol-short`, `sol-load` and `sol-dut`, seen through injected error terms: `e00 = 0.01 + 0.03 exp(-jω 0.5 ns)`, `e11 = 0.08 exp(-jω 1 ns)` and `e01e10 = 0.85 exp(-jω 2 ns)`.

The values are a fixture, not a property of any analyzer.

## 8. What these analyses cannot settle

- **Accuracy of this unit.** Every real result is as good as the standards and the plane. Accuracy after calibration is ND-14, and needs approved measurements of known standards.
- **Physical standards.** A real calibration needs an open, a short and a load, at a fixed reference plane with a fixed lead and adapters. The load's resistance should ideally be measured, and is given with `--load-ohm`. The repo holds no evidence of which standards exist at the bench: NOT DETERMINABLE.
- **Approval scope.** Ruling C (DECISIONS "Ruling C") widens Ruling A: a standing approval in the Ruling C form also covers kiosk sweeps "into an open, a short, a 50 Ω load, or a coax with no far-end connection or with a resistor on it". So the standards sweeps for U04 and the cable sweeps for U06, U08, U09 and U10 can run under it, on the bench, one sweep per click, with `--fixture open`, `short`, `load`, `coax-open` or `coax-terminated`. A standing file in the Ruling A form still covers only `--fixture dummy-load`. The fixture is the operator's label: software cannot verify it. Antenna use, which U02 is, stays out under both: "never an antenna or transmitter path".
  > **Superseded 2026-12-07 by Ruling C.** The paragraph read: "Ruling A approves kiosk sweeps "while the analyzer sits on the bench into a dummy load". Whether sweeps into an open or short standard, or into a disconnected cable (U04, U06, U08, U09, U10), fall inside it is not stated in DECISIONS: NOT DETERMINABLE from the repo. Antenna use, which U02 is, "stays out"."
- **Open-standard range.** See §1 limits.

## References

[3] RigExpert, "Getting started with the ZERO," product page. Archived 16 Jul. 2026. [Online]. Available: https://web.archive.org/web/20260716105137/https://old.rigexpert.com/products/antenna-analyzers/aa-30-zero/getting-started-with-the-zero/ (accessed 7 Dec. 2026).

[5] RigExpert, "AA-30.ZERO specifications," product page. Archived 22 Aug. 2025. [Online]. Available: https://web.archive.org/web/20250822222953/https://old.rigexpert.com/products/antenna-analyzers/aa-30-zero/specifications-zero/ (accessed 7 Dec. 2026).

[7] Rig Expert Ukraine Ltd., "AA-30 / AA-54 Antenna Analyzer User's manual," 12 Jun. 2014. Archived 4 Dec. 2024. [Online]. Available: https://web.archive.org/web/20241204022659/https://rigexpert.com/files/product_documentation/aa3054/aa-30-54-manual.pdf (accessed 7 Dec. 2026).

[10] RigExpert, "RigExpertZero library for Arduino," blog, 12 Feb. 2020. Archived 16 Jun. 2026. [Online]. Available: https://web.archive.org/web/20260616060539/https://old.rigexpert.com/rigexpertzero-library-for-arduino/ (accessed 7 Dec. 2026).

[12] RigExpert, "AntScope2 for Rasberry Pi (Raspbian)," blog, 4 Dec. 2019. Archived 7 Jun. 2026. [Online]. Available: https://web.archive.org/web/20260607075347/https://old.rigexpert.com/antscope2-for-rasberry-pi-raspbian/ (accessed 7 Dec. 2026).

[17] RigExpertDev, AA-30.ZERO, commit e3ae122. Licence: none stated. https://github.com/RigExpertDev/AA-30.ZERO

[18] Rig Expert Ukraine Ltd., AntScope2, commit 72f6bab. Licence: GNU GPL version 3 (text of `LICENSE.txt` at that commit). https://github.com/rigexpert/AntScope2

[19] K4HEZ, AntScopeZ, commit 771100f. Licence: MIT for its own source files, GNU GPL version 3 or later for the combined program (per its `LICENSE.txt`). https://github.com/K4HEZ/AntScopeZ

[20] A. Pede, rigexpert-swift, commit e1e4f28. Licence: MIT. https://github.com/andreapede/rigexpert-swift

[22] jazzkutya, aa30zero-wifi, commit c2ed77c. Licence: MIT. https://github.com/jazzkutya/aa30zero-wifi

[23] zzzzhuzhuo, pyvna, commit 991e1b4. Licence: none stated. https://github.com/zzzzhuzhuo/pyvna

[24] E. Kinnee, AA-30-ZERO, commit 0cf992c. Licence: GNU GPL version 2. https://github.com/ekinnee/AA-30-ZERO

Reference numbers and entries are those of `docs/CAPABILITY_SURVEY.md`, which records how each was read. No source code from them was copied into this repository; the formulas here are written from the cited descriptions and from standard theory.
