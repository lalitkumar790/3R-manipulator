#!/usr/bin/env python3
"""Standalone virtual output-encoder study for a planar 3R arm.

No MuJoCo or hardware dependency. This is a stochastic kinematic/drivetrain
model, intentionally isolated from the original simulator.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
from pathlib import Path
from statistics import mean, pstdev

LINKS_MM = (120.0, 100.0, 60.0)
COUNTS_PER_REV = 4096
ENCODER_STEP_DEG = 360.0 / COUNTS_PER_REV
MOTOR_STEP_DEG = 360.0 / 4096.0  # assumed 28BYJ-48 half-step output resolution
BACKLASH_DEG = (1.0, 1.2, 1.5)  # illustrative assumptions, not measured
DRIFT_DEG_PER_MIN = (0.05, 0.05, 0.08)  # illustrative assumptions
REPEATABILITY_SIGMA_DEG = (0.15, 0.15, 0.20)  # illustrative assumptions
MISSED_STEP_PROBABILITY = 0.001  # illustrative per-commanded-step probability
TARGET_POSE_DEG = (30.0, -45.0, 20.0)
DEFAULT_TRIALS = 10000
DEFAULT_SEED = 42
DEFAULT_DURATION_MIN = 10.0


def fk_mm(q_deg: tuple[float, float, float]) -> tuple[float, float]:
    a, b, c = (math.radians(v) for v in q_deg)
    l1, l2, l3 = LINKS_MM
    return (
        l1 * math.cos(a) + l2 * math.cos(a + b) + l3 * math.cos(a + b + c),
        l1 * math.sin(a) + l2 * math.sin(a + b) + l3 * math.sin(a + b + c),
    )


def quantize_deg(angle_deg: float, counts_per_rev: int = COUNTS_PER_REV) -> float:
    count = round((angle_deg % 360.0) * counts_per_rev / 360.0)
    return count * 360.0 / counts_per_rev


def distance_mm(p: tuple[float, float], q: tuple[float, float]) -> float:
    return math.hypot(p[0] - q[0], p[1] - q[1])


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = (len(ordered) - 1) * fraction
    lo, hi = math.floor(index), math.ceil(index)
    if lo == hi:
        return ordered[lo]
    return ordered[lo] * (hi - index) + ordered[hi] * (index - lo)


def simulate(trials: int = DEFAULT_TRIALS, seed: int = DEFAULT_SEED,
             duration_min: float = DEFAULT_DURATION_MIN) -> tuple[list[dict], dict]:
    if trials < 1:
        raise ValueError("trials must be positive")
    if duration_min < 0:
        raise ValueError("duration_min cannot be negative")

    rng = random.Random(seed)
    rows: list[dict] = []
    ideal_pose = fk_mm(TARGET_POSE_DEG)
    joint_errors: list[list[float]] = [[], [], []]
    cart_errors: list[float] = []
    encoder_cart_errors: list[float] = []
    missed_counts = [0, 0, 0]

    # Alternate approach direction to expose direction-dependent backlash.
    for trial in range(trials):
        direction = 1 if trial % 2 == 0 else -1
        target = tuple(direction * v for v in TARGET_POSE_DEG)
        ideal_xy = fk_mm(target)
        actual_q, encoder_q, missed_this_trial = [], [], []

        for j in range(3):
            signed_target = target[j]
            commanded_steps = round(signed_target / MOTOR_STEP_DEG)
            step_direction = 1 if commanded_steps >= 0 else -1
            n_steps = abs(commanded_steps)
            missed = sum(1 for _ in range(n_steps)
                         if rng.random() < MISSED_STEP_PROBABILITY)
            missed_counts[j] += missed
            missed_this_trial.append(missed)

            motor_angle = commanded_steps * MOTOR_STEP_DEG - (
                step_direction * missed * MOTOR_STEP_DEG
            )
            # Half-backlash offset changes with approach direction.
            backlash_offset = direction * BACKLASH_DEG[j] / 2.0
            drift = DRIFT_DEG_PER_MIN[j] * duration_min
            noise = rng.gauss(0.0, REPEATABILITY_SIGMA_DEG[j])
            actual = motor_angle + backlash_offset + drift + noise
            sensed = quantize_deg(actual)
            actual_q.append(actual)
            encoder_q.append(sensed)
            joint_errors[j].append(actual - signed_target)

        actual_xy = fk_mm(tuple(actual_q))
        encoder_xy = fk_mm(tuple(encoder_q))
        cart_errors.append(distance_mm(actual_xy, ideal_xy))
        encoder_cart_errors.append(distance_mm(encoder_xy, ideal_xy))

        row = {
            "trial": trial + 1,
            "approach_direction": direction,
            "ideal_x_mm": ideal_xy[0],
            "ideal_y_mm": ideal_xy[1],
            "actual_x_mm": actual_xy[0],
            "actual_y_mm": actual_xy[1],
            "encoder_x_mm": encoder_xy[0],
            "encoder_y_mm": encoder_xy[1],
            "actual_cartesian_error_mm": cart_errors[-1],
            "encoder_cartesian_error_mm": encoder_cart_errors[-1],
        }
        for j in range(3):
            row[f"joint{j+1}_ideal_deg"] = target[j]
            row[f"joint{j+1}_actual_deg"] = actual_q[j]
            row[f"joint{j+1}_encoder_deg"] = encoder_q[j]
            row[f"joint{j+1}_error_deg"] = actual_q[j] - target[j]
            row[f"joint{j+1}_missed_steps"] = missed_this_trial[j]
        rows.append(row)

    joint_stats = {}
    for j in range(3):
        vals = joint_errors[j]
        joint_stats[f"joint{j+1}"] = {
            "mean_error_deg": mean(vals),
            "std_error_deg": pstdev(vals),
            "rmse_deg": math.sqrt(mean(v * v for v in vals)),
            "total_missed_steps": missed_counts[j],
        }

    summary = {
        "study": "standalone_virtual_output_encoder_3R",
        "trials": trials,
        "seed": seed,
        "duration_min": duration_min,
        "assumptions_not_measurements": {
            "links_mm": LINKS_MM,
            "encoder_counts_per_revolution": COUNTS_PER_REV,
            "encoder_resolution_deg": ENCODER_STEP_DEG,
            "motor_step_deg": MOTOR_STEP_DEG,
            "backlash_deg": BACKLASH_DEG,
            "drift_deg_per_min": DRIFT_DEG_PER_MIN,
            "repeatability_sigma_deg": REPEATABILITY_SIGMA_DEG,
            "missed_step_probability": MISSED_STEP_PROBABILITY,
            "target_pose_deg": TARGET_POSE_DEG,
        },
        "joint_error_statistics": joint_stats,
        "actual_end_effector_error_mm": {
            "mean": mean(cart_errors),
            "std": pstdev(cart_errors),
            "rmse": math.sqrt(mean(v * v for v in cart_errors)),
            "p95": percentile(cart_errors, 0.95),
            "max": max(cart_errors),
        },
        "encoder_estimated_end_effector_error_mm": {
            "mean": mean(encoder_cart_errors),
            "std": pstdev(encoder_cart_errors),
            "rmse": math.sqrt(mean(v * v for v in encoder_cart_errors)),
            "p95": percentile(encoder_cart_errors, 0.95),
            "max": max(encoder_cart_errors),
        },
        "interpretation": (
            "Synthetic model output only. Not physical measurements and not "
            "a validated model of the actual gearbox or motor."
        ),
    }
    return rows, summary


def write_outputs(out_dir: Path, trials: int, seed: int, duration_min: float) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, summary = simulate(trials, seed, duration_min)
    csv_path = out_dir / "encoder_trials.csv"
    json_path = out_dir / "encoder_summary.json"
    if rows:
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return {"csv": str(csv_path), "summary": str(json_path), "results": summary}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=DEFAULT_TRIALS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--duration-min", type=float, default=DEFAULT_DURATION_MIN)
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()
    result = write_outputs(args.out, args.trials, args.seed, args.duration_min)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
