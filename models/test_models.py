"""Physical checks for the two-phase comparison on both corridor inputs."""
import unittest

import numpy as np

from compare_models import DEFAULT_INPUT, corridor_data, example_data, run_comparison
from linear_maxband import solve_maxband_milp
from non_linear_webster import build_constraints, platoon_delay_exact


class ComparisonTests(unittest.TestCase):
    def test_bands_fit_greens_and_follow_travel_time(self):
        for inputs, ids, limits in (corridor_data(DEFAULT_INPUT), example_data()):
            with self.subTest(lights=ids):
                q, s, n, travel, lost, _ = inputs
                cycle, green, offsets, _, result = solve_maxband_milp(q, s, travel, lost, **limits)
                self.assertAlmostEqual(offsets[0], 0)
                forward = result.x[3:3+n]
                # The reverse slack measures time left AFTER the band passes.
                reverse = green / cycle - result.x[3+n:3+2*n] - result.x[2]
                clock = np.r_[0, np.cumsum(travel)] / cycle
                for start, width, arrival in ((forward, result.x[1], clock),
                                              (reverse, result.x[2], -clock)):
                    self.assertTrue(np.all(start >= -1e-7))
                    self.assertTrue(np.all(start + width <= green / cycle + 1e-7))
                    error = offsets + start - arrival - start[0]
                    np.testing.assert_allclose(error, np.round(error), atol=1e-7)

    def test_saved_input_and_feasibility(self):
        inputs, ids, limits = corridor_data(DEFAULT_INPUT)
        q, s, n, _, lost, share = inputs
        self.assertEqual(ids, ["051", "040", "063", "034"])
        self.assertEqual(share, 0.8)
        self.assertGreater(len(set(lost)), 1)
        bounds, constraints = build_constraints(q, s, lost, **limits)
        result = run_comparison(inputs, limits, starts=3)
        self.assertEqual(result["zero_offsets"]["offsets_s"], [0.] * n)
        for method in ("zero_offsets", "maxband", "slsqp"):
            plan = result[method]
            cycle = plan["cycle_s"]
            x = np.r_[cycle, plan["green_s"], np.array(plan["offsets_s"]) / cycle]
            self.assertTrue(np.all(bounds.lb <= x + 1e-7))
            self.assertTrue(np.all(x <= bounds.ub + 1e-7))
            self.assertTrue(np.all(constraints.A @ x <= constraints.ub + 1e-6))
        valid = [v for v in result["start_delays"] if v is not None]
        self.assertAlmostEqual(min(valid), result["slsqp"]["delay_veh_h_per_h"])

    def test_platoon_delay_including_cycle_boundary(self):
        for phase in (0, 17, 38, 75, 94):
            arrivals = (phase + (np.arange(4000) + 0.5) / 100) % 100
            wait = np.where(arrivals < 38, 0, 100 - arrivals)
            self.assertAlmostEqual(platoon_delay_exact(phase, 40, 38, 100), wait.mean())

    def test_infeasible_cycle(self):
        (q, s, _, travel, lost, _), _, _ = example_data()
        with self.assertRaises(ValueError):
            solve_maxband_milp(q, s, travel, lost, C_max=20)


if __name__ == "__main__":
    unittest.main()
