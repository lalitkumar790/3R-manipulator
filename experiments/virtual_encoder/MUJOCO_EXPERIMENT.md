# MuJoCo drawing + virtual encoder experiment

This experiment extends the isolated encoder study by driving an isolated copy of the repository's
provisional `scene.xml` (`scene_mujoco.xml`) with time-stepped MuJoCo dynamics. It does not
change the original simulator or firmware.

## Run

From the repository root:

```bash
python -m pip install mujoco numpy
python experiments/virtual_encoder/mujoco_drawing.py --shape rectangle --samples 120
python experiments/virtual_encoder/mujoco_drawing.py --shape circle --samples 160
python experiments/virtual_encoder/mujoco_drawing.py --shape triangle --samples 120
```

Outputs are written to `experiments/virtual_encoder/results/` by default:
per-sample CSV trajectory logs and a JSON summary for each shape.

## What is actually simulated

- MuJoCo integrates the joint and pen-lift generalized coordinates using the
  masses/inertias, gravity, timestep, damping, armature and actuator force
  limits specified in `scene.xml`.
- Position actuators drive the three revolute joints; their finite force limits
  permit tracking error under load.
- The pen-tip contact proxy and desk plane use MuJoCo contact/friction
  parameters from the scene.
- The experiment adds assumed backlash offsets, cumulative missed-step
  offsets, time-dependent drift and repeatability perturbations to actuator
  commands.
- Joint positions are quantized to a virtual 4096-count/revolution output
  encoder. Encoder-derived FK is compared with the ideal DH path and the
  MuJoCo pen-tip site position.

## Interpretation limits

This is a dynamics-enabled simulation, but it is **not yet a validated
physical digital twin**. The existing scene's link inertias, damping,
armature, actuator gains/force limits and contact proxy are provisional
engineering estimates. The backlash, missed-step, drift and noise values are
assumed overlays, not experimentally identified drivetrain parameters.
There is no measured pen-paper coefficient, paper compliance, ink model,
motor electrical/thermal model, encoder hardware or calibration data.

Report results as *MuJoCo simulation under stated model assumptions*. Do not
describe them as actual hardware drift, measured backlash, physical
repeatability or measured pen-tip error.

## Reproducibility

- Random seed defaults to 42.
- MuJoCo timestep is 0.002 s.
- Shapes: rectangle, circle and triangle.
- The script records target joint angles, simulated joint angles, encoder
  angles, pen-tip position, encoder-FK position, contact count and assumed
  missed-step totals.

## Status

Source integration is committed. Numerical output is not included as a
verified result until the script has been run in an environment with the
MuJoCo Python package installed and the output inspected.
