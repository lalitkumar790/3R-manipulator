import math, unittest
from scripts.simulate_drivetrain_effects import fk_xy, summary, wrap_rad

class MuJoCoEffectsMathTests(unittest.TestCase):
    def test_fk_straight(self):
        x,y=fk_xy((0,0,0))
        self.assertAlmostEqual(x,.280,places=9)
        self.assertAlmostEqual(y,0,places=9)
    def test_wrap(self):
        self.assertAlmostEqual(wrap_rad(math.radians(181)),math.radians(-179))
    def test_summary(self):
        s=summary([1,-1])
        self.assertAlmostEqual(s["rmse"],1)
        self.assertAlmostEqual(s["range"],2)

if __name__=="__main__": unittest.main()
