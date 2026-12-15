# MuJoCo drawing experiment — executed results

## Execution provenance

- Engine: MuJoCo Python
- GitHub Actions workflow: [run #3](https://github.com/lalitkumar790/3R-manipulator/actions/runs/49499688774)
- Ten independent stochastic seeds: 42–51
- Three paths: rectangle, circle and triangle
- 120 samples per path per repetition
- Integration timestep: 0.002 s
- Virtual output encoder: 4096 counts/revolution (0.087890625 degrees/count)
- CI unit tests, MuJoCo scene smoke test, all 30 trajectory runs, aggregation and figure generation completed successfully.

## Aggregated pen-tip errors

All errors are in millimetres. RMSE/P95/max are calculated over all path samples and all ten stochastic repetitions.

| Shape | Repetitions | MuJoCo pen-tip RMSE | P95 | Maximum | Encoder-FK RMSE | Simulated repeatability σ |
|---|---:|---:|---:|---:|---:|---:|
| Rectangle | 10 | 6.176 | 10.111 | 11.807 | 6.160 | 0.525 |
| Circle | 10 | 5.662 | 6.833 | 30.508 | 5.650 | 0.447 |
| Triangle | 10 | 5.713 | 7.463 | 21.308 | 5.689 | 0.487 |

Repeatability sigma is the RMS of the per-waypoint two-dimensional spread across the ten simulation runs. It is a **simulation repeatability statistic**, not physical robot repeatability.

## Joint tracking error spread

Standard deviation of MuJoCo joint tracking error over all repetitions and path samples:

| Shape | J1 σ | J2 σ | J3 σ |
|---|---:|---:|---:|
| Rectangle | 0.906° | 1.175° | 1.268° |
| Circle | 0.991° | 0.894° | 1.223° |
| Triangle | 0.897° | 0.889° | 1.169° |

## Interpretation

1. The MuJoCo pen-tip RMSE is approximately 5.66–6.18 mm for the chosen drawing paths and controller settings.
2. Simulated repeatability spread is approximately 0.45–0.52 mm across ten stochastic repetitions.
3. The circle and triangle maximum errors (30.51 mm and 21.31 mm) are substantially larger than their P95 values. These outliers should be investigated before drawing a performance conclusion.
4. Encoder-FK error is close to the MuJoCo pen-tip error in this run; this is not proof that encoder feedback closes the control loop. The current script records virtual encoder estimates but does not use them as feedback to a closed-loop controller.
5. Backlash, drift, missed-step probability, repeatability noise, masses/inertias, actuator limits and contact settings are model assumptions or provisional scene values. None are measured from the physical prototype.

## Generated files

The workflow artifact contains per-seed trajectory CSVs, per-shape JSON summaries, the aggregated CSV/JSON and three PNG trajectory comparisons:

- rectangle_mujoco_mean_path.png
- circle_mujoco_mean_path.png
- triangle_mujoco_mean_path.png

Download them from the [GitHub Actions run artifacts](https://github.com/lalitkumar790/3R-manipulator/actions/runs/49499688774).

## Research boundary

This is a dynamics-enabled simulation study, not a validated physical digital twin. Real motor torque curves, gearbox backlash, missed-step rates, output encoder readings, paper friction, pen compliance and repeated hardware trials remain future calibration/measurement work. Do not report these simulation results as physical measurements.
