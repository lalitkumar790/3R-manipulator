#!/usr/bin/env python3
"""MuJoCo drawing experiment for the 3R manipulator.

Uses the repository's provisional scene.xml. This is a dynamics simulation,
not a calibrated model of the physical prototype.
"""
from __future__ import annotations
import argparse, csv, json, math, random
from pathlib import Path
import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SCENE = Path(__file__).resolve().parent / "scene_mujoco.xml"
LINKS = (0.120, 0.100, 0.060)
CPR = 4096
BACKLASH_DEG = (1.0, 1.2, 1.5)
DRIFT_DEG_PER_MIN = (0.05, 0.05, 0.08)
NOISE_SIGMA_DEG = (0.15, 0.15, 0.20)
MISS_PROB = 0.001
MOTOR_STEP_DEG = 360.0 / 4096.0

def fk(q):
    a,b,c=q
    return (LINKS[0]*math.cos(a)+LINKS[1]*math.cos(a+b)+LINKS[2]*math.cos(a+b+c),
            LINKS[0]*math.sin(a)+LINKS[1]*math.sin(a+b)+LINKS[2]*math.sin(a+b+c))

def ik(x,y,heading=0.0,elbow=-1):
    wx=x-LINKS[2]*math.cos(heading); wy=y-LINKS[2]*math.sin(heading)
    co=(wx*wx+wy*wy-LINKS[0]**2-LINKS[1]**2)/(2*LINKS[0]*LINKS[1])
    if not -1 <= co <= 1: raise ValueError(f"Unreachable pen point {(x,y)}")
    q2=elbow*math.acos(max(-1,min(1,co)))
    q1=math.atan2(wy,wx)-math.atan2(LINKS[1]*math.sin(q2),LINKS[0]+LINKS[1]*math.cos(q2))
    return (q1,q2,heading-q1-q2)

def drawing_path(shape, samples):
    pts=[]
    if shape=="rectangle":
        corners=[(.145,-.025),(.195,-.025),(.195,.025),(.145,.025),(.145,-.025)]
        edges=4
    elif shape=="circle":
        return [(0.170+.022*math.cos(2*math.pi*i/samples),
                 .022*math.sin(2*math.pi*i/samples)) for i in range(samples)]
    elif shape=="triangle":
        corners=[(.170,.030),(.195,-.022),(.145,-.022),(.170,.030)]; edges=3
    else:
        raise ValueError("shape must be rectangle, circle or triangle")
    per=max(2,samples//edges)
    for i in range(edges):
        a,b=corners[i],corners[i+1]
        for k in range(per):
            t=k/per; pts.append((a[0]*(1-t)+b[0]*t,a[1]*(1-t)+b[1]*t))
    return pts

def quantize(angle):
    return round((angle%(2*math.pi))*CPR/(2*math.pi))*2*math.pi/CPR

def run(shape="rectangle", samples=120, duration_scale=1.0, seed=42, output=Path("mujoco_results")):
    rng=random.Random(seed)
    model=mujoco.MjModel.from_xml_path(str(SCENE))
    data=mujoco.MjData(model)
    model.opt.timestep=0.002
    joint_names=["joint1","joint2","joint3"]
    actuator_names=["motor1","motor2","motor3"]
    joint_ids=[mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_JOINT,n) for n in joint_names]
    actuator_ids=[mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_ACTUATOR,n) for n in actuator_names]
    qadr=[model.jnt_qposadr[i] for i in joint_ids]
    dofadr=[model.jnt_dofadr[i] for i in joint_ids]
    site_id=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_SITE,"pen_tip")
    pen_act=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_ACTUATOR,"pen_servo")
    if min(joint_ids+actuator_ids+[site_id,pen_act]) < 0:
        raise RuntimeError("Required joints, actuators or pen_tip site missing from scene.xml")
    points=drawing_path(shape,samples)
    targets=[ik(x,y) for x,y in points]
    output.mkdir(parents=True,exist_ok=True)
    rows=[]
    previous=np.array(targets[0])
    backlash_state=np.zeros(3)
    missed_cumulative=np.zeros(3,dtype=int)
    last_direction=np.zeros(3)
    repeatability_offsets=np.zeros(3)
    # Warm start at first target with pen raised; then lower onto the writing plane.
    for j,aid in enumerate(actuator_ids): data.ctrl[aid]=targets[0][j]
    data.ctrl[pen_act]=0.012
    for _ in range(1000): mujoco.mj_step(model,data)
    data.ctrl[pen_act]=0.0
    steps_per_point=max(20,int(0.12*duration_scale/model.opt.timestep))
    for index,target in enumerate(targets):
        target=np.asarray(target)
        delta=target-previous
        repeatability_offsets=np.radians([rng.gauss(0.0, NOISE_SIGMA_DEG[j]) for j in range(3)])
        direction=np.sign(delta)
        for j in range(3):
            if direction[j] and last_direction[j] and direction[j]!=last_direction[j]:
                backlash_state[j]=direction[j]*math.radians(BACKLASH_DEG[j])*0.5
            last_direction[j]=direction[j] if direction[j] else last_direction[j]
            commanded_steps=abs(round(math.degrees(delta[j])/MOTOR_STEP_DEG))
            newly_missed=sum(rng.random()<MISS_PROB for _ in range(commanded_steps))
            missed_cumulative[j]+=newly_missed
        for k in range(steps_per_point):
            alpha=(k+1)/steps_per_point
            elapsed_min=(data.time/60.0)
            for j,aid in enumerate(actuator_ids):
                ramp=previous[j]+alpha*delta[j]
                lost=math.radians(missed_cumulative[j]*MOTOR_STEP_DEG)*np.sign(target[j]-targets[0][j] or 1.0)
                drift=math.radians(DRIFT_DEG_PER_MIN[j])*elapsed_min
                data.ctrl[aid]=ramp+backlash_state[j]+lost+drift+repeatability_offsets[j]
            mujoco.mj_step(model,data)
        q=np.array([data.qpos[a] for a in qadr])
        qd=np.array([data.qvel[a] for a in dofadr])
        enc=np.array([quantize(v) for v in q])
        tip=np.array(data.site_xpos[site_id])
        ideal_xy=np.array(fk(target))
        actual_xy=np.array(tip[:2])
        encoder_xy=np.array(fk(enc))
        rows.append({
            "sample":index,"time_s":data.time,
            "ideal_x_mm":ideal_xy[0]*1000,"ideal_y_mm":ideal_xy[1]*1000,
            "mujoco_tip_x_mm":actual_xy[0]*1000,"mujoco_tip_y_mm":actual_xy[1]*1000,
            "encoder_fk_x_mm":encoder_xy[0]*1000,"encoder_fk_y_mm":encoder_xy[1]*1000,
            "mujoco_pen_error_mm":float(np.linalg.norm(actual_xy-ideal_xy)*1000),
            "encoder_fk_error_mm":float(np.linalg.norm(encoder_xy-ideal_xy)*1000),
            "contact_count":int(data.ncon),
            **{f"j{j+1}_target_deg":math.degrees(target[j]) for j in range(3)},
            **{f"j{j+1}_mujoco_deg":math.degrees(q[j]) for j in range(3)},
            **{f"j{j+1}_encoder_deg":math.degrees(enc[j]) for j in range(3)},
            **{f"j{j+1}_velocity_rad_s":qd[j] for j in range(3)},
            **{f"j{j+1}_missed_steps":int(missed_cumulative[j]) for j in range(3)}
        })
        previous=target.copy()
    csv_path=output/f"{shape}_mujoco_trajectory.csv"
    with csv_path.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    pen_errors=[r["mujoco_pen_error_mm"] for r in rows]
    enc_errors=[r["encoder_fk_error_mm"] for r in rows]
    def stats(v):
        a=np.asarray(v)
        return {"mean_mm":float(a.mean()),"rmse_mm":float(np.sqrt(np.mean(a*a))),
                "p95_mm":float(np.percentile(a,95)),"max_mm":float(a.max())}
    summary={
        "engine":"MuJoCo","scene":str(SCENE.relative_to(ROOT)),
        "shape":shape,"samples":len(rows),"simulation_time_s":data.time,
        "timestep_s":float(model.opt.timestep),"encoder_counts_per_rev":CPR,
        "repeatability_noise_sigma_deg":NOISE_SIGMA_DEG,
        "assumptions_not_hardware_measurements":{
            "backlash_deg":BACKLASH_DEG,"drift_deg_per_min":DRIFT_DEG_PER_MIN,
            "encoder_noise_sigma_deg":NOISE_SIGMA_DEG,
            "missed_step_probability_per_commanded_step":MISS_PROB,
            "motor_step_deg":MOTOR_STEP_DEG
        },
        "mujoco_pen_tip_error":stats(pen_errors),
        "encoder_fk_error":stats(enc_errors),
        "joint_model":"position actuators with force limits; inertial bodies; hinge damping/armature; geom friction and pen/desk contact as defined by scene.xml",
        "limitations":[
            "Scene inertias and motor force limits are provisional CAD/model estimates, not measured motor specifications.",
            "The stochastic encoder disturbance model is an assumed overlay, not a physical gearbox model.",
            "The MuJoCo pen contact sphere is a proxy; paper deformation, ink deposition and real pen friction are not calibrated.",
            "The output-side virtual encoder quantizes MuJoCo joint positions; no physical encoder is installed."
        ]
    }
    (output/f"{shape}_mujoco_summary.json").write_text(json.dumps(summary,indent=2))
    return summary

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--shape",choices=["rectangle","circle","triangle"],default="rectangle")
    p.add_argument("--samples",type=int,default=120)
    p.add_argument("--duration-scale",type=float,default=1.0)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--out",type=Path,default=Path(__file__).parent/"results")
    a=p.parse_args()
    print(json.dumps(run(a.shape,a.samples,a.duration_scale,a.seed,a.out),indent=2))
if __name__=="__main__": main()
