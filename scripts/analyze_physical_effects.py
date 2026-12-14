#!/usr/bin/env python3
"""Estimate physical 3R backlash, missed motor steps, hold drift, repeatability and pen-tip error.

The input must contain independent measurements. Motor encoder angles are required
for a direct missed-step estimate; output-link angles alone cannot distinguish missed
motor steps from backlash, compliance, or calibration error.
"""
import argparse, csv, json, math, statistics
from collections import defaultdict
from pathlib import Path

JOINTS = (1, 2, 3)

def wrap(v):
    return (v + 180.0) % 360.0 - 180.0

def mean(xs):
    return statistics.fmean(xs) if xs else None

def spread(xs):
    if not xs: return {}
    return {"mean": mean(xs), "std_population": statistics.pstdev(xs),
            "range": max(xs)-min(xs), "min": min(xs), "max": max(xs)}

def fk_xy(q):
    q1,q2,q3 = map(math.radians,q)
    return (120*math.cos(q1)+100*math.cos(q1+q2)+60*math.cos(q1+q2+q3),
            120*math.sin(q1)+100*math.sin(q1+q2)+60*math.sin(q1+q2+q3))

def num(row,key):
    v=row.get(key,"")
    return float(v) if v is not None and str(v).strip() else None

def analyze(path, outdir, steps_per_rev):
    with path.open(newline="",encoding="utf-8-sig") as f:
        reader=csv.DictReader(f); fields=reader.fieldnames or []; rows=list(reader)
    required=[f"ideal_q{j}_deg" for j in JOINTS]+[f"measured_q{j}_deg" for j in JOINTS]
    missing=[x for x in required if x not in fields]
    if missing: raise ValueError("Missing columns: "+", ".join(missing))
    if not rows: raise ValueError("No measurement rows")
    enriched=[]
    for idx,r in enumerate(rows,1):
        ideal=[num(r,f"ideal_q{j}_deg") for j in JOINTS]
        actual=[num(r,f"measured_q{j}_deg") for j in JOINTS]
        if any(v is None for v in ideal+actual): raise ValueError(f"Missing angle at row {idx}")
        err=[wrap(actual[k]-ideal[k]) for k in range(3)]
        ix,iy=fk_xy(ideal)
        px,py=num(r,"measured_pen_x_mm"),num(r,"measured_pen_y_mm")
        tip=math.hypot(px-ix,py-iy) if px is not None and py is not None else None
        d={"row":idx,"target_id":r.get("target_id","").strip(),
           "approach_dir":r.get("approach_dir","").strip().lower(),
           "time_s":num(r,"time_s"),"joint_error_deg":err,"tip_error_mm":tip,
           "measured_q":actual,"ideal_q":ideal,"motor_step_error":{}}
        for k,j in enumerate(JOINTS):
            cmd=num(r,f"commanded_steps_q{j}")
            enc=num(r,f"motor_encoder_q{j}_deg")
            if cmd is not None and enc is not None and steps_per_rev[k]:
                # Relative to first recorded encoder angle and commanded step count.
                # This is a motor-side encoder comparison, not inferred from link angle.
                first=next((num(rr,f"motor_encoder_q{j}_deg") for rr in rows
                            if num(rr,f"motor_encoder_q{j}_deg") is not None),None)
                first_cmd=next((num(rr,f"commanded_steps_q{j}") for rr in rows
                                if num(rr,f"commanded_steps_q{j}") is not None),None)
                expected=(cmd-first_cmd)*360.0/steps_per_rev[k]
                observed=enc-first  # preserve multi-turn encoder travel; do not wrap rotations
                d["motor_step_error"][f"joint{j}"]=(expected-observed)*steps_per_rev[k]/360.0
        enriched.append(d)

    # Direction-reversal backlash: compare output joint angle at same target
    # approached from positive and negative directions.
    by_target=defaultdict(list)
    for d in enriched:
        if d["target_id"] and d["approach_dir"] in ("positive","negative"):
            by_target[d["target_id"]].append(d)
    backlash={f"joint{j}":[] for j in JOINTS}
    for target, group in by_target.items():
        pos=[x for x in group if x["approach_dir"]=="positive"]
        neg=[x for x in group if x["approach_dir"]=="negative"]
        if pos and neg:
            for k,j in enumerate(JOINTS):
                backlash[f"joint{j}"].append(abs(mean([x["measured_q"][k] for x in pos])-
                                                  mean([x["measured_q"][k] for x in neg])))
    # Hold drift: slope and total angle change during repeated same-target samples.
    holds=defaultdict(list)
    for d in enriched:
        if d["target_id"] and d["time_s"] is not None:
            holds[(d["target_id"],d["approach_dir"])].append(d)
    drift={f"joint{j}":[] for j in JOINTS}
    drift_slopes={f"joint{j}":[] for j in JOINTS}
    for key,g in holds.items():
        g=sorted(g,key=lambda x:x["time_s"])
        if len(g)<2 or g[-1]["time_s"]<=g[0]["time_s"]: continue
        dt=g[-1]["time_s"]-g[0]["time_s"]
        for k,j in enumerate(JOINTS):
            delta=wrap(g[-1]["measured_q"][k]-g[0]["measured_q"][k])
            drift[f"joint{j}"].append(abs(delta))
            drift_slopes[f"joint{j}"].append(delta/dt)

    # Repeatability: within-target scatter, kept separate by approach direction.
    repeat={}
    for (target,direction),g in holds.items():
        if len(g)<2: continue
        repeat[f"{target}|{direction or 'unspecified'}"]={
            f"joint{j}_deg":spread([x["measured_q"][k] for x in g])
            for k,j in enumerate(JOINTS)}
        tipvals=[x["tip_error_mm"] for x in g if x["tip_error_mm"] is not None]
        if tipvals: repeat[f"{target}|{direction or 'unspecified'}"]["pen_tip_error_mm"]=spread(tipvals)

    # Per-row joint errors and independently measured XY pen-tip errors.
    joint_error={f"joint{j}_deg":spread([x["joint_error_deg"][k] for x in enriched])
                 for k,j in enumerate(JOINTS)}
    tip_errors=[x["tip_error_mm"] for x in enriched if x["tip_error_mm"] is not None]
    motor_errors={f"joint{j}_equivalent_steps":spread(
        [x["motor_step_error"][f"joint{j}"] for x in enriched
         if f"joint{j}" in x["motor_step_error"]]) for j in JOINTS}

    outdir.mkdir(parents=True,exist_ok=True)
    report={
      "classification":"physical_measurement_analysis",
      "sample_count":len(enriched),
      "backlash_deg_direction_reversal":{k:spread(v) for k,v in backlash.items()},
      "missed_motor_steps_equivalent":motor_errors,
      "mechanical_hold_drift_deg_endpoint_change":{k:spread(v) for k,v in drift.items()},
      "mechanical_hold_drift_deg_per_s":{k:spread(v) for k,v in drift_slopes.items()},
      "repeatability_by_target_and_approach":repeat,
      "joint_tracking_error_deg":joint_error,
      "independently_measured_pen_tip_xy_error_mm":spread(tip_errors),
      "coverage":{
        "backlash_pairs":sum(bool([x for x in g if x["approach_dir"]=="positive"]) and
                             bool([x for x in g if x["approach_dir"]=="negative"])
                             for g in by_target.values()),
        "hold_groups":sum(len(g)>=2 for g in holds.values()),
        "motor_encoder_rows":{f"joint{j}":sum(f"joint{j}" in x["motor_step_error"] for x in enriched) for j in JOINTS},
        "pen_tip_xy_rows":len(tip_errors)},
      "limitations":[
        "Backlash is estimated from direction-reversal output-angle hysteresis at matched target poses; ensure repeated measurements and stable zero.",
        "Missed steps are directly estimated only from motor-shaft encoder angle versus commanded steps and calibrated steps/revolution. Link-side angles cannot isolate missed steps.",
        "Hold drift is endpoint angular change and linear slope during a stationary hold; thermal or structural causes need separate instrumentation.",
        "Repeatability is within-target scatter, reported separately by approach direction.",
        "Pen-tip error requires independent measured_pen_x_mm and measured_pen_y_mm; FK-only estimates are not physical pen-tip measurements.",
        "Calibrate encoder zero, sign, gear ratio, steps/revolution, camera scale and measurement uncertainty before publication."
      ]}
    (outdir/"physical_effects_summary.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    with (outdir/"per_sample_physical_errors.csv").open("w",newline="",encoding="utf-8") as f:
        cols=["row","target_id","approach_dir","time_s","joint1_error_deg","joint2_error_deg","joint3_error_deg","measured_pen_tip_error_mm"]
        w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
        for x in enriched:
            w.writerow(dict(zip(cols,[x["row"],x["target_id"],x["approach_dir"],x["time_s"],
                *x["joint_error_deg"],x["tip_error_mm"]])))
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",type=Path); p.add_argument("--output-dir",type=Path,default=Path("physical-results"))
    p.add_argument("--steps-per-rev",default="0,0,0",
                   help="Calibrated motor steps/rev for joints 1,2,3; nonzero values required with motor encoder columns")
    a=p.parse_args()
    spr=[float(x) for x in a.steps_per_rev.split(",")]
    if len(spr)!=3 or any(x<0 for x in spr): p.error("--steps-per-rev must be three nonnegative values")
    print(json.dumps(analyze(a.csv,a.output_dir,spr),indent=2))
if __name__=="__main__": main()
