import unittest

from simulate_encoder import (
    COUNTS_PER_REV, ENCODER_STEP_DEG, fk_mm, quantize_deg, simulate,
)


class VirtualEncoderTests(unittest.TestCase):
    def test_encoder_resolution(self):
        self.assertAlmostEqual(ENCODER_STEP_DEG, 360.0 / 4096)
        self.assertEqual(COUNTS_PER_REV, 4096)

    def test_quantization_is_on_encoder_grid(self):
        value = quantize_deg(12.34)
        self.assertAlmostEqual(value / ENCODER_STEP_DEG,
                               round(value / ENCODER_STEP_DEG))

    def test_fk_zero_pose(self):
        x, y = fk_mm((0.0, 0.0, 0.0))
        self.assertAlmostEqual(x, 280.0)
        self.assertAlmostEqual(y, 0.0)

    def test_simulation_is_reproducible(self):
        rows_a, summary_a = simulate(trials=20, seed=7, duration_min=10)
        rows_b, summary_b = simulate(trials=20, seed=7, duration_min=10)
        self.assertEqual(rows_a, rows_b)
        self.assertEqual(summary_a, summary_b)

    def test_simulation_outputs_requested_trials(self):
        rows, summary = simulate(trials=25, seed=1)
        self.assertEqual(len(rows), 25)
        self.assertEqual(summary["trials"], 25)
        self.assertIn("encoder_estimated_end_effector_error_mm", summary)


if __name__ == "__main__":
    unittest.main()
