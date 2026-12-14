#!/usr/bin/env python3
"""MuJoCo-only 3R drivetrain-effect experiment.

This injects configurable *synthetic* drivetrain effects into the existing MJCF:
output backlash, missed motor steps, slow joint bias drift, and trial repeatability
noise. MuJoCo then simulates the torque-limited mechanism and pen-tip site.

These are sensitivity-analysis parameters, NOT measured properties of the robot.
"""
from __future__ import annotations
import argparse, csv, json, math, random, statistics
from collections import defaultdict
from pathlib import Path

LINKS=(0.120,0.100,0.060)
STEP_RAD=2*math.pi/4096.0
POSES=[
    ("P0", (0.0, 0.0, 0.0)),
    ("P1", (math.radians(25), math.radians(-35), math.radians(10))),
    ("P2", (math.radians(-25), math.radians(35), math.radians(-10))),
    ("P3", (math.radians(40), math.radians(-20), math.radians(-20))),
]

def fk_xy(q):
    a,b,c=q
    return (LINKS[0]*math.cos(a)+LINKS[1]*math.cos(a+b)+LINKS[2]*math.cos(a+b+c),
            LINKS[0]*math.sin(a)+LINKS[1]*math.sin(a+b)+LINKS[2]*math.sin(a+b+c))

def wrap_rad(x):
    return (x+math.pi)%(2*math.pi)-math.pi

def summary(xs):
    if not xs: return None
    return {"mean":statistics.fmean(xs),"mae":statistics.fmean(abs(x) for x in xs),
            "rmse":math.sqrt(statistics.fmean(x*x for x in xs)),
            "max_abs":max(abs(x) for x in xs),
            "std_population":statistics.pstdev(xs),"range":max(xs)-min(xs)}

def run(args):
    try:
        import mujoco
    except ImportError as exc:
        raise SystemExit("Install MuJoCo Python package first: pip install mujoco") from exc
    root=Path(__file__).resolve().parents[1]
    model=mujoco.MjModel.from_xml_path(str(root/"scene.xml"))
    data=mujoco.MjData(model)
    joint_ids=[mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_JOINT,f"joint{i}") for i in (1,2,3)]
    actuator_ids=[mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_ACTUATOR,f"motor{i}") for i in (1,2,3)]
    qadr=[model.jnt_qposadr[j] for j in joint_ids]
    site_id=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_SITE,"pen_tip")
    if min(joint_ids+actuator_ids+[site_id])<0: raise RuntimeError("Expected joint, actuator, or pen_tip site missing from scene.xml")

    rng=random.Random(args.seed)
    # Pose sequence is deliberately traversed forward and backward to expose hysteresis.
    sequence=[]
    for repeat in range(args.repeats):
        order=POSES if repeat%2==0 else list(reversed(POSES))
        for name,q in order: sequence.append((repeat,name,q))
    previous_target=[0.0]*3
    motor_steps=[0,0,0]
    previous_direction=[0,0,0]
    rows=[]
    elapsed=0.0
    for repeat,name,target in sequence:
        q_target=list(target)
        approach=[]
        for j in range(3):
            delta=q_target[j]-previous_target[j]
            direction=1 if delta>1e-9 else (-1 if delta< -1e-9 else previous_direction[j])
            approach.append(direction)
            commanded=round(q_target[j]/STEP_RAD)
            delta_steps=commanded-motor_steps[j]
            lost=rng.binomial(abs(delta_steps),args.missed_step_probability) if hasattr(rng,"binomial") else sum(rng.random()<args.missed_step_probability for _ in range(abs(delta_steps)))
            signed_lost=(1 if delta_steps>=0 else -1)*lost
            motor_steps[j]+=delta_steps-signed_lost
            previous_direction[j]=direction
            # Output backlash: direction-dependent lost motion after reversal.
            backlash_offset=direction*math.radians(args.backlash_deg[j])/2 if direction else 0.0
            # Trial-to-trial repeatability is an independent static joint offset.
            repeat_offset=math.radians(rng.gauss(0,args.repeatability_std_deg[j]))
            # Slow thermal/compliance-like drift grows with simulated elapsed time.
            drift=math.radians(args.drift_deg_per_min[j])*elapsed/60.0
            step_output=motor_steps[j]*STEP_RAD
            q_target[j]=step_output-backlash_offset+repeat_offset+drift
        # Reset only simulation time? Keep qpos/dynamics continuous across all target visits.
        for j,aid in enumerate(actuator_ids):
            data.ctrl[aid]=q_target[j]
        # Settle each target for requested simulated duration using MJCF torque limits.
        ticks=max(1,int(args.settle_seconds/model.opt.timestep))
        for _ in range(ticks):
            mujoco.mj_step(model,data)
        elapsed+=ticks*model.opt.timestep
        actual=[float(data.qpos[a]) for a in qadr]
        tip=[float(v) for v in data.site_xpos[site_id]]
        ideal_xy=fk_xy(target)
        tip_error=math.hypot(tip[0]-ideal_xy[0],tip[1]-ideal_xy[1])*1000
        joint_err=[math.degrees(wrap_rad(actual[j]-target[j])) for j in range(3)]
        rows.append({"repeat":repeat+1,"target_id":name,
          "approach_dir":",".join("+" if x>0 else "-" if x<0 else "hold" for x in approach),
          "sim_time_s":elapsed,
          **{f"ideal_q{j+1}_deg":math.degrees(target[j]) for j in range(3)},
          **{f"sim_q{j+1}_deg":math.degrees(actual[j]) for j in range(3)},
          **{f"joint{j+1}_error_deg":joint_err[j] for j in range(3)},
          **{f"pen_tip_{axis}_mm":tip[k]*1000 for k,axis in enumerate("xyz")},
          "ideal_pen_x_mm":ideal_xy[0]*1000,"ideal_pen_y_mm":ideal_xy[1]*1000,
          "pen_tip_xy_error_mm":tip_error,
          **{f"injected_missed_steps_q{j+1}":lost_this_move[j] for j in range(3)},
          **{f"commanded_motor_steps_q{j+1}":commanded_this_move[j] for j in range(3)}})
        # Store exact injected missed-step count as cumulative commanded-vs-delivered count.
        for j in range(3):
            rows[-1][f"delivered_motor_steps_q{j+1}"]=motor_steps[j]
        previous_target=list(target)
    # Aggregate output-side hysteresis for same target visited from opposite directions.
    by_target=defaultdict(list)
    for row in rows: by_target[row["target_id"]].append(row)
    backlash={f"joint{j+1}_deg":{} for j in range(3)}
    for name,group in by_target.items():
        for j in range(3):
            pos=[r[f"sim_q{j+1}_deg"] for r in group if "+" in r["approach_dir"].split(",")[j]]
            neg=[r[f"sim_q{j+1}_deg"] for r in group if "-" in r["approach_dir"].split(",")[j]]
            if pos and neg:
                backlash[f"joint{j+1}_deg"][name]=abs(statistics.fmean(pos)-statistics.fmean(neg))
    report={
      "evidence_class":"synthetic_MuJoCo_sensitivity_simulation_not_hardware_measurement",
      "samples":len(rows),"simulated_time_s":elapsed,
      "injected_parameters":{
        "backlash_deg_per_joint":args.backlash_deg,
        "missed_step_probability_per_commanded_step":args.missed_step_probability,
        "drift_deg_per_min_per_joint":args.drift_deg_per_min,
        "repeatability_noise_std_deg_per_joint":args.repeatability_std_deg,
        "steps_per_revolution_assumed":4096,"random_seed":args.seed,
        "settle_seconds_per_target":args.settle_seconds},
      "simulated_output_backlash_hysteresis_deg":backlash,
      "injected_missed_motor_steps_total":{f"joint{j+1}":sum(r[f"injected_missed_steps_q{j+1}"] for r in rows) for j in range(3)},
      "commanded_motor_steps_total":{f"joint{j+1}":sum(r[f"commanded_motor_steps_q{j+1}"] for r in rows) for j in range(3)},
      "joint_tracking_error_deg":{f"joint{j+1}":summary([r[f"joint{j+1}_error_deg"] for r in rows]) for j in range(3)},
      "simulated_pen_tip_xy_error_mm":summary([r["pen_tip_xy_error_mm"] for r in rows]),
      "repeatability_by_target_joint_deg":{
        name:{f"joint{j+1}":summary([r[f"sim_q{j+1}_deg"] for r in group]) for j in range(3)}
        for name,group in by_target.items()},
      "limitations":[
        "Backlash, missed-step probability, drift rate and repeatability noise are user-selected synthetic parameters, not identified from the physical robot.",
        "Missed steps are injected as lost commanded motor-step increments; the MJCF does not contain a calibrated stepper electromagnetic/gearbox model.",
        "The existing MJCF position actuators and force limits determine simulated tracking response.",
        "Pen-tip error is MuJoCo site position versus ideal planar FK target, not measured ink-mark error.",
        "Results are valid for sensitivity comparison only until parameters are calibrated against independent hardware measurements."
      ]}
    out=Path(args.output_dir);out.mkdir(parents=True,exist_ok=True)
    with (out/"mujoco_effects_per_sample.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (out/"mujoco_effects_summary.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))

def triple(s):
    vals=[float(x) for x in s.split(",")]
    if len(vals)!=3 or any(x<0 for x in vals): raise argparse.ArgumentTypeError("provide three nonnegative comma-separated values")
    return vals

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--backlash-deg",type=triple,default=[1.0,1.2,1.5])
    p.add_argument("--missed-step-probability",type=float,default=0.001)
    p.add_argument("--drift-deg-per-min",type=triple,default=[0.05,0.05,0.08])
    p.add_argument("--repeatability-std-deg",type=triple,default=[0.15,0.15,0.2])
    p.add_argument("--repeats",type=int,default=6)
    p.add_argument("--settle-seconds",type=float,default=1.0)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--output-dir",default="mujoco-effects-results")
    a=p.parse_args()
    if not 0<=a.missed_step_probability<1: p.error("missed-step probability must be in [0,1)")
    if a.repeats<2 or a.settle_seconds<=0: p.error("use at least two repeats and positive settle time")
    run(a)
if __name__=="__main__": main()
