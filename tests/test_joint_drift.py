import csv, tempfile, unittest
from pathlib import Path
from scripts.analyze_joint_drift import analyze, dh_fk_mm, fk_xy_mm, wrap_deg

class DriftAnalysisTests(unittest.TestCase):
    def test_zero_pose(self):
        x,y=fk_xy_mm([0,0,0])
        self.assertAlmostEqual(x,280); self.assertAlmostEqual(y,0)
    def test_dh_stack(self):
        x,y,z=dh_fk_mm([0,0,0])
        self.assertAlmostEqual(x,280); self.assertAlmostEqual(y,0); self.assertAlmostEqual(z,1)
    def test_angle_wrap(self):
        self.assertAlmostEqual(wrap_deg(179-(-179)),-2)
    def test_csv_outputs_and_mujoco(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); src=root/"run.csv"
            fields=["time_s","ideal_q1_deg","ideal_q2_deg","ideal_q3_deg",
                    "measured_q1_deg","measured_q2_deg","measured_q3_deg",
                    "mujoco_q1_deg","mujoco_q2_deg","mujoco_q3_deg"]
            with src.open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
                w.writerow(dict(zip(fields,["0","0","0","0","1","0","0","0.5","0","0"])))
            result=analyze(src,root/"out")
            self.assertEqual(result["samples"],1)
            self.assertAlmostEqual(result["hardware_joint_error_deg"]["joint1"]["rms"],1)
            self.assertTrue(result["mujoco_included"])
            self.assertTrue((root/"out"/"per_sample_errors.csv").exists())

if __name__=="__main__": unittest.main()
