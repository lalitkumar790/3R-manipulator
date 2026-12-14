#!/usr/bin/env python3
"""Compare ideal 3R joint commands with MuJoCo and measured hardware angles.

Required CSV columns (degrees): ideal_q1_deg..ideal_q3_deg and
measured_q1_deg..measured_q3_deg. Optional: time_s and mujoco_q1_deg..q3.
Hardware angles must be independently measured; open-loop step counters are
not shaft feedback.
"""
from __future__ import annotations
import argparse, csv, json, math, statistics
from pathlib import Path

LINKS_MM = (120.0, 100.0, 60.0)
DH_D_MM = (55.0, 14.0, 14.0)
TOOL_Z_OFFSET_MM = -82.0

def wrap_deg(value):
    return (value + 180.0) % 360.0 - 180.0

def fk_xy_mm(q_deg):
    q = [math.radians(v) for v in q_deg]
    cumulative = (q[0], q[0]+q[1], q[0]+q[1]+q[2])
    return (sum(a*math.cos(t) for a,t in zip(LINKS_MM,cumulative)),
            sum(a*math.sin(t) for a,t in zip(LINKS_MM,cumulative)))

def dh_transform(a_mm, alpha_deg, d_mm, theta_deg):
    alpha, theta = math.radians(alpha_deg), math.radians(theta_deg)
    ca,sa,ct,st = math.cos(alpha),math.sin(alpha),math.cos(theta),math.sin(theta)
    return [[ct,-st*ca,st*sa,a_mm*ct],
            [st,ct*ca,-ct*sa,a_mm*st],
            [0.0,sa,ca,d_mm],[0.0,0.0,0.0,1.0]]

def dh_fk_mm(q_deg):
    t = [[1.0 if i==j else 0.0 for j in range(4)] for i in range(4)]
    for a,d,q in zip(LINKS_MM,DH_D_MM,q_deg):
        m=dh_transform(a,0.0,d,q)
        t=[[sum(t[i][k]*m[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
    return t[0][3],t[1][3],t[2][3]+TOOL_Z_OFFSET_MM

def stats(values):
    if not values: return {}
    av=[abs(v) for v in values]
    return {"mean_signed":statistics.fmean(values),
            "mean_absolute":statistics.fmean(av),
            "rms":math.sqrt(statistics.fmean(v*v for v in values)),
            "maximum_absolute":max(av),
            "standard_deviation":statistics.pstdev(values)}

def position_error(reference, observed):
    x0,y0=fk_xy_mm(reference); x1,y1=fk_xy_mm(observed)
    return math.hypot(x1-x0,y1-y0)

def analyze(input_csv, output_dir):
    required=[f"{kind}_q{i}_deg" for kind in ("ideal","measured") for i in range(1,4)]
    mj_cols=[f"mujoco_q{i}_deg" for i in range(1,4)]
    angle=[[],[],[]]; mj_angle=[[],[],[]]; tip=[]; mj_tip=[]; output=[]
    with input_csv.open(newline="",encoding="utf-8-sig") as stream:
        reader=csv.DictReader(stream)
        missing=[c for c in required if c not in (reader.fieldnames or [])]
        if missing: raise ValueError("Missing required CSV columns: "+", ".join(missing))
        has_mj=all(c in (reader.fieldnames or []) for c in mj_cols)
        for n,row in enumerate(reader,1):
            ideal=[float(row[f"ideal_q{i}_deg"]) for i in range(1,4)]
            measured=[float(row[f"measured_q{i}_deg"]) for i in range(1,4)]
            err=[wrap_deg(measured[i]-ideal[i]) for i in range(3)]
            for i,v in enumerate(err): angle[i].append(v)
            p=position_error(ideal,measured); tip.append(p)
            item={"sample":n,"time_s":float(row["time_s"]) if row.get("time_s") else None,
                  "joint1_error_deg":err[0],"joint2_error_deg":err[1],
                  "joint3_error_deg":err[2],"hardware_tip_error_mm":p}
            if has_mj and all(row.get(c,"").strip() for c in mj_cols):
                q=[float(row[c]) for c in mj_cols]
                e=[wrap_deg(q[i]-ideal[i]) for i in range(3)]
                for i,v in enumerate(e): mj_angle[i].append(v)
                pe=position_error(ideal,q); mj_tip.append(pe)
                item.update({"mujoco_joint1_error_deg":e[0],"mujoco_joint2_error_deg":e[1],
                             "mujoco_joint3_error_deg":e[2],"mujoco_tip_error_mm":pe})
            output.append(item)
    if not output: raise ValueError("Input CSV contains no measurement rows.")
    output_dir.mkdir(parents=True,exist_ok=True)
    with (output_dir/"per_sample_errors.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(output[0])); writer.writeheader(); writer.writerows(output)
    summary={"evidence_class":"measured_hardware_input_required","samples":len(output),
      "geometry_mm":{"a1":120.0,"a2":100.0,"a3":60.0,"d1":55.0,"d2":14.0,"d3":14.0,
                     "tool_z_offset":-82.0,"nominal_tip_z":1.0},
      "hardware_joint_error_deg":{f"joint{i+1}":stats(angle[i]) for i in range(3)},
      "hardware_tip_error_mm":stats(tip),"mujoco_included":bool(mj_tip),
      "mujoco_joint_error_deg":({f"joint{i+1}":stats(mj_angle[i]) for i in range(3)} if mj_tip else None),
      "mujoco_tip_error_mm":stats(mj_tip) if mj_tip else None,
      "warning":"Hardware values require independent physical angle measurements. Arduino step counters are commanded positions, not shaft feedback."}
    (output_dir/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    return summary

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_csv",type=Path)
    parser.add_argument("--output-dir",type=Path,default=Path("drift-results"))
    args=parser.parse_args()
    print(json.dumps(analyze(args.input_csv,args.output_dir),indent=2))

if __name__=="__main__": main()
