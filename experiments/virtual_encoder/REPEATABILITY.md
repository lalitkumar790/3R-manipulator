# Repeated MuJoCo validation

The CI workflow runs ten deterministic-seed repetitions (seeds 42–51) for rectangle, circle and triangle drawing paths. It aggregates simulated path repeatability, pen-tip tracking error, encoder-FK error, and per-joint tracking error. These statistics quantify repeatability of the assumed simulation model only; they are not physical repeatability measurements. The workflow publishes CSV, JSON and PNG artifacts for each run.
