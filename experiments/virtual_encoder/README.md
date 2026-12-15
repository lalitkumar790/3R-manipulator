# Virtual Joint-Encoder Simulation — Planar 3R

## Isolation and scope

This experiment lives under `experiments/virtual_encoder/` and is independent
of the original MuJoCo model, browser simulator, firmware, and existing
research branches. It does not edit `scene.xml`, the original kinematics
module, or the hardware code.

The model is a standalone stochastic **kinematic/drivetrain simulation**. It
adds a virtual output-side encoder to each of the three joints, models
quantization, backlash, missed steps, slow bias drift, and repeatability noise,
and compares the ideal, simulated actual, and encoder-reported end-effector
positions.

The original encoder-only script remains a standalone kinematic/drivetrain
study. A separate MuJoCo extension is now provided in `mujoco_drawing.py`
with its own `scene_mujoco.xml`; see `MUJOCO_EXPERIMENT.md`. Neither model
claims that the assumed disturbances match the real robot.

## Geometry

- Link lengths: 120, 100, 60 mm.
- Planar forward kinematics:

```text
x = 120 cos(q1) + 100 cos(q1+q2) + 60 cos(q1+q2+q3)
y = 120 sin(q1) + 100 sin(q1+q2) + 60 sin(q1+q2+q3)
```

Angles in the equation are in radians.

## Encoder and drivetrain assumptions

| Parameter | J1 | J2 | J3 |
|---|---:|---:|---:|
| Encoder counts/rev | 4096 | 4096 | 4096 |
| Encoder increment | 0.0878906° | 0.0878906° | 0.0878906° |
| Backlash assumption | 1.0° | 1.2° | 1.5° |
| Drift assumption | 0.05°/min | 0.05°/min | 0.08°/min |
| Repeatability noise sigma | 0.15° | 0.15° | 0.20° |

Additional assumptions:
- Motor output step increment: 360/4096 = 0.0878906°.
- Missed-step probability: 0.001 per commanded step.
- Default run: 10,000 trials, random seed 42, 10-minute drift interval.
- Target pose: (30°, -45°, 20°); approach direction alternates to exercise
  direction-dependent backlash.
- The encoder is modelled at the joint output, after the drivetrain error.
- Encoder quantization rounds the simulated joint angle to the nearest count.

All backlash, drift, noise, and missed-step parameters are **illustrative
simulation assumptions**, not measured motor specifications. The 4096-count
encoder is a virtual sensor choice; it is not evidence that physical encoders
are installed.

## Equations and analytical checks

Encoder increment:

```text
360° / 4096 = 0.087890625° per count
```

Maximum quantization error per joint:

```text
±0.087890625° / 2 = ±0.0439453125°
```

For a conservative planar end-effector bound, use the sum of each joint's
maximum downstream reach:

```text
r1 = 120 + 100 + 60 = 280 mm
r2 = 100 + 60 = 160 mm
r3 = 60 mm
E <= sum(ri * abs(delta_qi))   [delta_q in radians]
```

Analytical sensitivity values for the assumptions above:

| Effect | Calculation | Conservative bound |
|---|---|---:|
| Encoder quantization | all joints at half-count | 0.383 mm |
| Backlash | 280(1.0°)+160(1.2°)+60(1.5°), converted to radians | 9.81 mm |
| Drift after 10 min | 280(0.5°)+160(0.5°)+60(0.8°), converted to radians | 4.68 mm |
| One missed step at each joint | all joints lose one 0.0878906° step | 0.767 mm |
| Combined conservative scenario | backlash + drift + one missed step | 15.25 mm |
| Combined incl. quantization | previous line + quantization bound | 15.64 mm |

These are conservative, aligned-direction sensitivity bounds, not expected
trial averages. The Monte Carlo program produces distributions from its
specified random model and writes the actual run statistics to JSON and CSV.

A first-order RMS estimate for independent joint noise plus uniform encoder
quantization is approximately 0.88 mm. This is an analytical estimate and
should not be confused with the Monte Carlo output.

For a per-joint missed-step probability p=0.001 over n=1000 commanded steps:

```text
E[missed steps] = np = 1
P(at least one) = 1 - (1-p)^n = 63.23%
```

The default target pose does not command 1000 steps on every joint; its
missed-step count is generated from the actual number of steps needed for
that pose. The 1000-step calculation is a separate illustrative stress case.

## Run: encoder-only baseline

Requires Python 3.10+; standard library only.

From the repository root:

```bash
python experiments/virtual_encoder/simulate_encoder.py
```

Custom run:

```bash
python experiments/virtual_encoder/simulate_encoder.py --trials 10000 --seed 42 --duration-min 10 --out experiments/virtual_encoder/results
```

The default output directory is `results/` relative to the current working
directory. It produces:

- `encoder_trials.csv`: per-trial ideal, actual, and encoder-reported joint
  angles and Cartesian positions, plus errors and missed-step counts.
- `encoder_summary.json`: assumptions, per-joint error statistics, and
  actual/encoder-estimated Cartesian error mean, standard deviation, RMSE,
  95th percentile, and maximum.

Run tests:

```bash
cd experiments/virtual_encoder
python -m unittest -v
```

## Interpretation and paper reporting

Report Monte Carlo outputs as **simulation results under stated assumptions**.
Do not call them physical measurements or claim validated accuracy. State the
sensor location and resolution, random seed, number of trials, noise
distributions, backlash convention, drift interval, and missed-step model.

For hardware validation later, replace assumptions with measured encoder
counts, calibrated backlash from bidirectional approaches, drift over time,
missed-step counts, and repeated end-effector trials. Compare physical
measurements against the simulation distributions.

## Status

The source code and tests are committed on the isolated branch. Unless the
program has actually been run in a Python environment, no generated
Monte-Carlo result CSV/JSON should be described as an executed result.


## MuJoCo dynamics extension

Install the additional dependencies and run the separate drawing experiment:

```bash
python -m pip install mujoco numpy
python experiments/virtual_encoder/mujoco_drawing.py --shape rectangle
python experiments/virtual_encoder/mujoco_drawing.py --shape circle
python experiments/virtual_encoder/mujoco_drawing.py --shape triangle
```

The MuJoCo extension uses an isolated scene file and logs the simulated pen-tip
site, joint positions/velocities, virtual encoder estimates and contact count.
It is dynamics-enabled, but the scene inertias, actuator force limits, damping,
friction and stochastic drivetrain effects remain provisional assumptions.
See [MUJOCO_EXPERIMENT.md](MUJOCO_EXPERIMENT.md) for model scope and
interpretation restrictions.
