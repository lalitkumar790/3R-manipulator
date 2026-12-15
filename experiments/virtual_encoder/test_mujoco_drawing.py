import unittest
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mujoco_drawing as sim

try:
    import mujoco
except ImportError:
    mujoco = None


class MuJoCoDrawingTests(unittest.TestCase):
    def test_fk_ik_round_trip(self):
        q = sim.ik(0.170, 0.0)
        x, y = sim.fk(q)
        self.assertAlmostEqual(x, 0.170, places=6)
        self.assertAlmostEqual(y, 0.0, places=6)

    def test_paths_have_requested_sample_count(self):
        self.assertEqual(len(sim.drawing_path("rectangle", 120)), 120)
        self.assertEqual(len(sim.drawing_path("circle", 100)), 100)
        self.assertEqual(len(sim.drawing_path("triangle", 120)), 120)

    @unittest.skipIf(mujoco is None, "Install mujoco to run model integration smoke test")
    def test_scene_loads_and_has_required_joints(self):
        model = mujoco.MjModel.from_xml_path(str(sim.SCENE))
        for name in ("joint1", "joint2", "joint3", "pen_lift"):
            jid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, name)
            self.assertGreaterEqual(jid, 0)
        sid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "pen_tip")
        self.assertGreaterEqual(sid, 0)


if __name__ == "__main__":
    unittest.main()
