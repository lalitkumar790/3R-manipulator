#!/usr/bin/env python3
"""Aggregate repeated MuJoCo runs and create trajectory figures."""
import argparse, csv, json, math
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt

def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def aggregate(root, output):
    output.mkdir(parents=True, exist_ok=True)
    report = {"description":"Repeated stochastic MuJoCo simulation; not hardware repeatability","shapes":{}}
    for shape in ("rectangle","circle","triangle"):
        files=sorted(root.glob(f"seed-*/{shape}_mujoco_trajectory.csv"))
        if len(files)<2:
            raise RuntimeError(f"Need at least two seeds for {shape}; found {len(files)}")
        runs=[read_csv(p) for p in files]
        n=min(map(len,runs))
        runs=[r[:n] for r in runs]
        ideal_x=np.array([float(runs[0][i]["ideal_x_mm"]) for i in range(n)])
        ideal_y=np.array([float(runs[0][i]["ideal_y_mm"]) for i in range(n)])
        tip_x=np.array([[float(r[i]["mujoco_tip_x_mm"]) for i in range(n)] for r in runs])
        tip_y=np.array([[float(r[i]["mujoco_tip_y_mm"]) for i in range(n)] for r in runs])
        enc_x=np.array([[float(r[i]["encoder_fk_x_mm"]) for i in range(n)] for r in runs])
        enc_y=np.array([[float(r[i]["encoder_fk_y_mm"]) for i in range(n)] for r in runs])
        idealx=np.broadcast_to(ideal_x,(len(runs),n)); idealy=np.broadcast_to(ideal_y,(len(runs),n))
        pen_err=np.hypot(tip_x-idealx,tip_y-idealy)
        enc_err=np.hypot(enc_x-idealx,enc_y-idealy)
        joint={}
        for j in range(1,4):
            err=np.array([[float(r[i][f"j{j}_mujoco_deg"])-float(r[i][f"j{j}_target_deg"]) for i in range(n)] for r in runs])
            joint[f"J{j}"]={"mean_tracking_error_deg":float(err.mean()),"tracking_error_sigma_deg":float(err.std()),"tracking_error_rmse_deg":float(np.sqrt(np.mean(err**2))),"max_abs_tracking_error_deg":float(np.abs(err).max())}
        varx=tip_x.var(axis=0,ddof=1); vary=tip_y.var(axis=0,ddof=1)
        repeat_sigma=float(np.sqrt(np.mean(varx+vary)))
        summary={
          "repetitions":len(runs),"samples_per_path":n,
          "pen_tip_error_mm":{"mean":float(pen_err.mean()),"rmse":float(np.sqrt(np.mean(pen_err**2))),"p95":float(np.percentile(pen_err,95)),"max":float(pen_err.max())},
          "encoder_fk_error_mm":{"mean":float(enc_err.mean()),"rmse":float(np.sqrt(np.mean(enc_err**2))),"p95":float(np.percentile(enc_err,95)),"max":float(enc_err.max())},
          "simulation_repeatability_sigma_mm":repeat_sigma,
          "x_coordinate_sigma_mean_mm":float(np.sqrt(varx.mean())),
          "y_coordinate_sigma_mean_mm":float(np.sqrt(vary.mean())),
          "joint_tracking":joint,
          "seeds":[int(p.parent.name.replace("seed-","")) for p in files]
        }
        report["shapes"][shape]=summary
        fig,ax=plt.subplots(figsize=(7,5))
        ax.plot(ideal_x,ideal_y,label="Ideal DH path",linewidth=2)
        ax.plot(tip_x.mean(axis=0),tip_y.mean(axis=0),label="Mean MuJoCo pen-tip path",linewidth=1.5)
        ax.fill_between(ideal_x,ideal_y-0,ideal_y+0,alpha=0)  # retain identical x/y aspect without fabricated confidence band
        ax.set_aspect("equal","box");ax.set_xlabel("X (mm)");ax.set_ylabel("Y (mm)")
        ax.set_title(f"{shape.title()} — ideal vs mean MuJoCo path ({len(runs)} runs)")
        ax.grid(True);ax.legend();fig.tight_layout();fig.savefig(output/f"{shape}_mujoco_mean_path.png",dpi=170);plt.close(fig)
    (output/"repeated_mujoco_summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    with (output/"repeated_mujoco_summary.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(["shape","repetitions","samples","pen_tip_rmse_mm","pen_tip_p95_mm","pen_tip_max_mm","encoder_rmse_mm","repeatability_sigma_mm"])
        for shape,s in report["shapes"].items():
            w.writerow([shape,s["repetitions"],s["samples_per_path"],s["pen_tip_error_mm"]["rmse"],s["pen_tip_error_mm"]["p95"],s["pen_tip_error_mm"]["max"],s["encoder_fk_error_mm"]["rmse"],s["simulation_repeatability_sigma_mm"]])
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    print(json.dumps(aggregate(a.root,a.out),indent=2))
