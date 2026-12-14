import csv, tempfile, unittest
from pathlib import Path
from scripts.analyze_physical_effects import analyze

class PhysicalEffectsTests(unittest.TestCase):
    def test_backlash_drift_repeatability_and_pen_error(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); src=root/"physical.csv"
            fields=["time_s","target_id","approach_dir",
              "ideal_q1_deg","ideal_q2_deg","ideal_q3_deg",
              "measured_q1_deg","measured_q2_deg","measured_q3_deg",
              "commanded_steps_q1","commanded_steps_q2","commanded_steps_q3",
              "motor_encoder_q1_deg","motor_encoder_q2_deg","motor_encoder_q3_deg",
              "measured_pen_x_mm","measured_pen_y_mm"]
            records=[]
            for t,direction,q1 in [(0,"positive",1.0),(1,"positive",1.2),
                                   (2,"negative",0.0),(3,"negative",0.1)]:
                records.append([t,"P1",direction,0,0,0,q1,0,0,
                                t*10,0,0,t*0.8,0,0,280,0])
            with src.open("w",newline="") as f:
                w=csv.writer(f); w.writerow(fields); w.writerows(records)
            r=analyze(src,root/"out",[4096,4096,4096])
            self.assertEqual(r["coverage"]["backlash_pairs"],1)
            self.assertEqual(r["coverage"]["hold_groups"],2)
            self.assertEqual(r["coverage"]["pen_tip_xy_rows"],4)
            self.assertIsNotNone(r["backlash_deg_direction_reversal"]["joint1"]["mean"])
            self.assertTrue((root/"out"/"physical_effects_summary.json").exists())

if __name__=="__main__": unittest.main()
