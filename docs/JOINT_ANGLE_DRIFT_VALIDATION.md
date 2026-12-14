# 3R joint-angle and hardware-drift validation

## Evidence classes

Keep these separate:
1. Ideal/analytical: requested joint angles and CAD-derived DH geometry.
2. MuJoCo: simulated joint positions at matching sample times.
3. Physical hardware: independently measured shaft/link angles (encoder, calibrated vision, or documented protractor procedure).

MuJoCo tracking error is not real hardware drift.

## CAD-derived standard DH table

The current URDF/MJCF descriptions use parallel +Z revolute axes, pivot distances 120/100 mm, joint heights 55/69/83 mm, and pen axis 60 mm beyond joint 3.

| i | a_i (mm) | alpha_i | d_i (mm) | theta_i |
|---|---:|---:|---:|---|
| 1 | 120 | 0 deg | 55 | q1 |
| 2 | 100 | 0 deg | 14 | q2 |
| 3 | 60 | 0 deg | 14 | q3 |

The pen tip is 82 mm below joint 3, so nominal table height is 55+14+14-82 = 1 mm.

x = 120 cos(q1) + 100 cos(q1+q2) + 60 cos(q1+q2+q3)

y = 120 sin(q1) + 100 sin(q1+q2) + 60 sin(q1+q2+q3)

## Repository comparison

- This repository's physical controller is three 28BYJ-48 steppers with ULN2003 drivers on Arduino Uno, open loop. Firmware assumes nominal 4096 half-steps/output revolution, gear ratio 1.0 and direction sign +1; these are not calibrated constants.
- Firmware STATE reports software coil-step counters. It does not report encoder/shaft position. ACK means accepted; DONE means commanded counters reached target. Neither proves physical completion.
- The other repository's HARDWARE_INTEGRATION document proposes servo/STM32/sensors and explicitly says it is not commissioned. Its README likewise labels simulation and generated datasets as non-hardware evidence.
- Both main-branch descriptions currently use 120/100/60 mm planar geometry and 55/69/83 mm joint heights.
- The other repository's review flags a 57.5 mm pen offset in a Phase C/D model versus 60 mm in shared URDF/kinematics, plus inconsistent joint limits across software views. Resolve these before paper comparisons.


### Important model-to-hardware differences

- The native MuJoCo scene in this repository includes a 12 mm prismatic pen-lift joint. The Arduino firmware has PEN_LIFT_INSTALLED=false, so the real mechanism currently has no working pen lift. Keep that DOF disabled in any hardware-comparable simulation.
- The step conversion assumes 4096 half-steps per output revolution. Some 28BYJ-48 geartrains are closer to 4076. If a particular motor is actually 4076 but firmware remains configured for 4096, the idealized scale mismatch is about 0.442 deg at a 90 deg command, 0.883 deg at 180 deg, and 1.766 deg per full revolution. This is a conditional calculation, not a measured error; each motor must be calibrated independently.
- Firmware software guard is +/-150 deg, while the URDF and analytical script allow +/-180 deg. The other repository's kinematics configuration uses approximately +/-170 / +/-140 / +/-170 deg, and its repo review notes additional browser limits. Use measured mechanical limits as the final authority; do not mix these limit sets in one result.
- The 57.5 mm vs 60 mm tool-offset discrepancy in the other repository changes the modeled tool point by 2.5 mm along link 3 for an identical joint pose. The corresponding joint-angle difference for a fixed XY target depends on target pose and IK branch; it cannot be stated as one constant angle.

## CSV experiment format

Copy data/hardware_drift_template.csv. Required columns: ideal_q1_deg..ideal_q3_deg and measured_q1_deg..measured_q3_deg. Optional: time_s and mujoco_q1_deg..mujoco_q3_deg.

Measured angles must come from independent physical observation. Do not put Arduino STATE step counters into measured_q columns. For optical measurement, record camera calibration, pixel-to-mm scale, marker locations, frame rate and angle extraction method. For encoders, record resolution, mounting ratio, zero offset and direction.

Run:

    python scripts/analyze_joint_drift.py data/my_run.csv --output-dir drift-results

Outputs per_sample_errors.csv and summary.json with signed/absolute mean, RMS, maximum absolute error, population standard deviation, and FK-propagated tip XY error.

## What is computable now

From checked-in models: nominal DH transforms, ideal FK, nominal tip height, and ideal-vs-MuJoCo deviation when qpos is exported. No physical measurements are present in the repository.

Cannot currently claim physical backlash, missed steps, motor slip, repeatability, actual angular drift, or measured end-effector error. The firmware has no encoders and its counters are commanded positions.

## Minimum physical protocol

1. Support the arm mechanically; remove pen and writing contact. Use a hardwired power cutoff.
2. Establish a repeatable physical zero for each joint. Record how zero was established; firmware ZERO is only a manual declaration.
3. Move through safe poses across the workspace, approaching from both directions to expose backlash; perform at least five repeats per pose.
4. Independently measure all three actual joint angles at each settled pose. Do not infer them from step counts.
5. Log target angles, measured angles, timestamps, approach direction, payload, supply voltage, speed and measurement uncertainty.
6. Run the same target sequence in MuJoCo and export qpos at matching timestamps.
7. Report joint bias, MAE, RMSE, maximum absolute error, repeatability standard deviation and FK-propagated tip error, including instrument uncertainty and sample count.

No physical measurements are included in this branch; the analysis intentionally does not manufacture hardware drift numbers.


## Extended physical-effect metrics

For measured backlash, motor-side missed-step equivalents, stationary mechanical drift, repeatability, and independently observed pen-tip XY error, use the dedicated [physical characterization protocol](PHYSICAL_ERROR_CHARACTERIZATION.md), measurement template (`data/physical_effects_template.csv`), and `scripts/analyze_physical_effects.py`. These metrics are only populated when the corresponding independent observations are supplied.
