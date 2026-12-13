"""Physical checks for the two-phase comparison on both corridor inputs."""
import json
import unittest

import numpy as np

from audit_report import convexity_trial, restart_statistics, saturation_probe
from compare_models import (
    DEFAULT_INPUT, REPORT_INPUT, REPORT_MAXBAND, corridor_data, example_data,
    maxband_reference_plan, run_comparison,
)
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

    def test_report_inputs_and_reconstructed_maxband(self):
        historical, ids, limits = corridor_data(REPORT_INPUT)
        current, current_ids, current_limits = corridor_data(DEFAULT_INPUT)
        self.assertEqual(ids, current_ids)
        self.assertEqual(limits, current_limits)
        for index in (0, 2, 3, 4, 5):
            np.testing.assert_array_equal(historical[index], current[index])
        np.testing.assert_array_equal(np.argwhere(historical[1] != current[1]), [[1, 2], [1, 3]])

        reference = json.loads(REPORT_MAXBAND.read_bytes())
        result = run_comparison(historical, limits, starts=3, slsqp_start=(100.0, 57.0),
                                maxband_reference=reference)
        self.assertAlmostEqual(result["zero_offsets"]["delay_veh_h_per_h"], 142.9, places=1)
        self.assertAlmostEqual(result["maxband"]["delay_veh_h_per_h"], 126.3, places=1)
        self.assertEqual(result["slsqp_initial"], {"cycle_s": 100.0, "green_s": [57.0] * 4})

        q, s, _, travel, lost, _ = historical
        _, _, _, _, optimum = solve_maxband_milp(q, s, travel, lost, **limits)
        narrower = {**reference, "bandwidth_s": [reference["bandwidth_s"][0] - 1, reference["bandwidth_s"][1]]}
        with self.assertRaisesRegex(ValueError, "does not attain the optimal bandwidth"):
            maxband_reference_plan(narrower, historical, -optimum.fun)

    def test_platoon_delay_including_cycle_boundary(self):
        for phase in (0, 17, 38, 75, 94):
            arrivals = (phase + (np.arange(4000) + 0.5) / 100) % 100
            wait = np.where(arrivals < 38, 0, 100 - arrivals)
            self.assertAlmostEqual(platoon_delay_exact(phase, 40, 38, 100), wait.mean())

    def test_report_sensitivity_respects_the_other_clayton_limit(self):
        inputs, ids, limits = corridor_data(REPORT_INPUT)
        archive = json.loads(REPORT_INPUT.with_name("report_comparison.json").read_bytes())
        probe = saturation_probe(inputs, limits, archive["slsqp"], ids.index("034"))
        np.testing.assert_allclose(probe["clayton_sb_nb_saturation"], [0.9, 0.9], atol=1e-7)
        cases = probe["cases"]
        self.assertAlmostEqual(cases["clayton_sb_only"]["saving_veh_h_per_h"], 0.0, places=5)
        self.assertAlmostEqual(cases["clayton_sb_and_nb"]["saving_veh_h_per_h"], 0.19, places=2)
        self.assertAlmostEqual(cases["all_approaches"]["saving_veh_h_per_h"],
                               cases["clayton_sb_and_nb"]["saving_veh_h_per_h"], places=5)

    def test_restart_counts_exclude_failed_runs(self):
        stats = restart_statistics([114.2, None, 114.2005, 114.205, 142.9])
        self.assertEqual(stats["starts"], 5)
        self.assertEqual(stats["feasible_converged"], 4)
        self.assertEqual(stats["within_0_001_of_best"], 2)
        self.assertEqual(stats["within_0_01_of_best"], 3)

    def test_convexity_trial_saves_a_feasible_platoon_counterexample(self):
        inputs, _, limits = corridor_data(REPORT_INPUT)
        trial = convexity_trial(inputs, limits, pairs=128, seed=42)
        self.assertEqual(trial["webster_only"]["violations"], 0)
        self.assertGreater(trial["with_platoons"]["violations"], 0)
        counterexample = trial["with_platoons"]["largest_violation"]
        weight = counterexample["weight"]
        chord = weight * counterexample["delay_a"] + (1 - weight) * counterexample["delay_b"]
        self.assertAlmostEqual(counterexample["delay_blend"] - chord,
                               trial["with_platoons"]["largest_gap_veh_h_per_h"])

    def test_infeasible_cycle(self):
        (q, s, _, travel, lost, _), _, _ = example_data()
        with self.assertRaises(ValueError):
            solve_maxband_milp(q, s, travel, lost, C_max=20)


if __name__ == "__main__":
    unittest.main()
