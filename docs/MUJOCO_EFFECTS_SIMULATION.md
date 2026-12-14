# MuJoCo-only drivetrain effects experiment

This experiment is intentionally separate from physical hardware analysis. It loads the repository's `scene.xml` and injects configurable synthetic disturbances before the existing torque-limited MuJoCo actuators track each target.

## Effects represented

- **Backlash:** direction-dependent output deadband, applied as a half-gap offset after direction changes.
- **Missed steps:** stochastic loss of commanded motor-step increments, using a fixed 4096-step/rev assumption in this sensitivity model.
- **Mechanical drift:** slowly accumulating joint bias in degrees per simulated minute.
- **Repeatability:** independent Gaussian joint offset on each visit to a target.
- **Pen-tip error:** MuJoCo `pen_tip` site XY position compared with ideal planar FK for the requested target.

The experiment traverses four joint-space targets in forward and reverse order, repeats the cycle, and reports direction hysteresis, tracking error, per-target scatter and pen-tip XY error.

## Run

Install the project Python dependencies including MuJoCo:

    pip install mujoco
    python scripts/simulate_drivetrain_effects.py

Optional parameter sweep point:

    python scripts/simulate_drivetrain_effects.py --backlash-deg 0.5,1.0,1.5 --missed-step-probability 0.002 --drift-deg-per-min 0.02,0.04,0.06 --repeatability-std-deg 0.1,0.15,0.2 --repeats 10

Outputs:

- `mujoco-effects-results/mujoco_effects_summary.json`
- `mujoco-effects-results/mujoco_effects_per_sample.csv`

## Interpretation warning

Defaults are illustrative stress-test settings, not calibrated values for the 28BYJ-48, ULN2003, printed gears, bearings, or pen holder. This model does not reproduce the detailed electromagnetic stepper motor, gearbox tooth contact, friction hysteresis, thermal expansion, or ink/paper interaction. A high simulated pen-tip error means the selected synthetic assumptions plus MJCF dynamics produce that error; it is not evidence that the physical arm has the same error. Replace the parameters only after fitting them to measured hardware experiments.
