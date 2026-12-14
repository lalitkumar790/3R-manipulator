# Physical error characterization protocol

Run the second-stage physical analysis:

    python scripts/analyze_physical_effects.py data/physical_run.csv --steps-per-rev 4096,4096,4096 --output-dir physical-results

Use independently calibrated steps/revolution for each motor; 4096 is only an example, not a default truth. A direct missed-step estimate requires motor-shaft encoder angles in `motor_encoder_q1_deg..q3_deg` and commanded motor step counts in `commanded_steps_q1..q3`. It compares commanded angular travel against encoder-measured motor-shaft travel relative to the first sample. Without motor encoders, missed motor steps cannot be isolated from output backlash, gearbox compliance, or link deflection.

## Required physical evidence by metric

| Effect | Required observations | Calculation |
|---|---|---|
| Backlash | Same target ID reached from positive and negative directions; independently measured output-joint angles | Absolute difference between the direction-specific mean angles for each joint |
| Missed motor steps | Commanded step counts, motor-shaft encoder angles, calibrated steps/rev and encoder zero/sign | Commanded step travel minus encoder-derived step travel |
| Mechanical drift | Repeated stationary-hold samples with timestamps at a fixed target | Endpoint angle change and linear angular drift slope (deg/s) |
| Physical repeatability | At least 5 repeats per target and approach direction | Per-joint population standard deviation and range; separate direction groups |
| Real pen-tip error | Independently measured pen-tip XY coordinates, calibrated camera/measurement frame, ideal target pose | Euclidean XY error against ideal DH/FK target |

## Measurement discipline

- Record one row per settled observation. Reuse the same `target_id` for repeats of the same target.
- `approach_dir` must be `positive` or `negative` for backlash pairing. Do not mix approach directions.
- For hold drift, collect multiple time-stamped observations without issuing new motion commands.
- Calibrate motor encoder zero, sign, gear ratio and steps/revolution independently per axis.
- Record camera calibration, pixel-to-mm scale, marker/tool-tip localization uncertainty, and coordinate-frame alignment for pen-tip measurements.
- Measure the pen tip in the same XY frame used by FK; record Z separately if vertical error matters.
- Report sample counts and uncertainty. Do not treat Arduino coil-step counters as encoder feedback.
- Current 28BYJ-48 + ULN2003 setup is open-loop. If no motor-shaft encoders are installed, the missed-step metric must remain unavailable rather than be fabricated.
- The analyzer deliberately emits empty/null metric statistics when the corresponding sensor/protocol data is absent.
