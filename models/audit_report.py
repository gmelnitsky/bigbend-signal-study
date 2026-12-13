"""Check restart, saturation and convexity claims on the historical v3 model."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy import __version__ as scipy_version

from compare_models import (
    HISTORICAL_INPUT, HISTORICAL_SLSQP_START, feasible_timing, run_comparison,
    solve_slsqp, unpack_corridor,
)
from non_linear_webster import build_constraints, objective


def restart_statistics(scores):
    converged = np.array([score for score in scores if score is not None])
    best = float(converged.min())
    worst = float(converged.max())
    return dict(starts=len(scores), feasible_converged=len(converged),
                distinct_scores_rounded_to_0_001=len(np.unique(converged.round(3))),
                within_0_001_of_best=int(np.count_nonzero(converged - best <= 0.001)),
                within_0_01_of_best=int(np.count_nonzero(converged - best <= 0.01)),
                best_delay_veh_h_per_h=best, worst_delay_veh_h_per_h=worst,
                worst_above_best_pct=100 * (worst / best - 1))


def saturation_probe(inputs, limits, plan, light_index):
    """Reoptimize from the reported solution after relaxing specified approaches."""
    q, s, n, _, lost, _ = inputs
    cycle = plan["cycle_s"]
    initial = np.r_[cycle, plan["green_s"], np.asarray(plan["offsets_s"]) / cycle]
    original_delay = float(objective(initial, inputs))
    cap = limits["x_max"]
    relaxed_cap = cap + 0.01
    cases = {}
    for name, selection in (("clayton_sb_only", (light_index, 0)),
                            ("clayton_sb_and_nb", (light_index, slice(0, 2))),
                            ("all_approaches", (slice(None), slice(None)))):
        caps = np.full(q.shape, cap)
        caps[selection] = relaxed_cap
        bounds, constraints = build_constraints(q, s, lost, **{**limits, "x_max": caps})
        result = solve_slsqp(initial, inputs, bounds, constraints)
        if not result.success or not feasible_timing(result.x, bounds, constraints):
            raise RuntimeError(f"Local reoptimization failed for {name}: {result.message}")
        # Relaxing a bound leaves the original plan available if the solver returns a worse plan.
        chosen = result.x if result.fun < original_delay else initial
        delay = float(objective(chosen, inputs))
        cases[name] = dict(delay_veh_h_per_h=delay, saving_veh_h_per_h=original_delay - delay,
                           clayton_sb_nb_saturation=(q[light_index, :2] / s[light_index, :2]
                                                    * chosen[0] / chosen[1 + light_index]).tolist())

    return dict(initial_cap=cap, relaxed_cap=relaxed_cap, original_delay_veh_h_per_h=original_delay,
                clayton_sb_nb_flow_ratios=(q[light_index, :2] / s[light_index, :2]).tolist(),
                clayton_sb_nb_saturation=(q[light_index, :2] / s[light_index, :2]
                                           * cycle / initial[1 + light_index]).tolist(), cases=cases)


def sample_feasible_pairs(inputs, limits, pairs, seed):
    q, s, n, _, lost, _ = inputs
    flow_ratio = q / s / limits["x_max"]
    main = flow_ratio[:, :2].max(axis=1)
    side = flow_ratio[:, 2:].max(axis=1)
    minimum_green = limits["g_min"]
    # The two greens must fit in C - L. Expand the sum of their two maximums
    # into four inequalities in C, including both minimum-green floors.
    if np.any(main + side >= 1):
        raise ValueError("No feasible cycle for the supplied approach loads")
    cycle_min = max(limits["C_min"], float(np.max(lost + 2 * minimum_green)),
                    float(np.max((lost + minimum_green) / (1 - main))),
                    float(np.max((lost + minimum_green) / (1 - side))),
                    float(np.max(lost / (1 - main - side))))
    cycle_max = limits["C_max"]
    if cycle_min > cycle_max:
        raise ValueError("No feasible cycle within the specified bounds")
    bounds, constraints = build_constraints(q, s, lost, **limits)

    def plans(draws):
        cycle = cycle_min + draws[:, :1] * (cycle_max - cycle_min)
        low = np.maximum(minimum_green, cycle * main)
        high = cycle - lost - np.maximum(minimum_green, cycle * side)
        greens = low + draws[:, 1:n+1] * (high - low)
        offsets = draws[:, n+1:] * bounds.ub[n+2:]
        return np.column_stack((cycle, greens, np.zeros(len(draws)), offsets))

    # Draw A, B and the blend in that order for each pair. Each plan uses 2N draws.
    draws = np.random.default_rng(seed).random((pairs, 4*n + 1))
    left, right = plans(draws[:, :2*n]), plans(draws[:, 2*n:4*n])
    weight = draws[:, -1]
    blend = weight[:, None] * left + (1 - weight[:, None]) * right
    for batch in (left, right, blend):
        if (np.any(batch < bounds.lb - 1e-7) or np.any(batch > bounds.ub + 1e-7)
                or np.any(batch @ constraints.A.T > constraints.ub + 1e-6)):
            raise ValueError("Convexity sample contains an infeasible timing plan")
    return left, right, weight, blend, (cycle_min, cycle_max)


def convexity_trial(inputs, limits, pairs=20_000, seed=42):
    left, right, weight, blend, cycle_bounds = sample_feasible_pairs(inputs, limits, pairs, seed)
    tolerance = 1e-9
    outcomes = {}
    for label, platoon_share in (("webster_only", 0.0), ("with_platoons", inputs[-1])):
        model = (*inputs[:-1], platoon_share)
        a, b, midpoint = (np.fromiter((objective(x, model) for x in batch), float, count=pairs)
                           for batch in (left, right, blend))
        gap = midpoint - (weight * a + (1 - weight) * b)
        index = int(gap.argmax())
        outcomes[label] = dict(platoon_share=platoon_share,
                               violations=int(np.count_nonzero(gap > tolerance)),
                               largest_gap_veh_h_per_h=float(gap[index]))
        if gap[index] > tolerance:
            outcomes[label]["largest_violation"] = dict(plan_a=left[index].tolist(), plan_b=right[index].tolist(),
                                                      weight=float(weight[index]), delay_a=float(a[index]),
                                                      delay_b=float(b[index]), delay_blend=float(midpoint[index]))
    return dict(pairs=pairs, seed=seed, feasible_cycle_bounds_s=list(cycle_bounds),
                tolerance_veh_h_per_h=tolerance, **outcomes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42, help="Seed for each independent audit experiment")
    parser.add_argument("--pairs", type=int, default=20_000, help="Number of feasible plan pairs")
    parser.add_argument("--output", type=Path, help="Save the audit as JSON")
    args = parser.parse_args()
    if args.pairs < 1 or args.seed < 0:
        parser.error("--pairs must be positive and --seed must be nonnegative")

    content = HISTORICAL_INPUT.read_bytes().replace(b"\r\n", b"\n")
    data = json.loads(content)
    inputs, ids, limits = unpack_corridor(data)
    comparison = run_comparison(inputs, limits, seed=args.seed, slsqp_start=HISTORICAL_SLSQP_START)
    result = dict(dataset_version=data["dataset_version"], input_sha256=sha256(content).hexdigest(),
                  numpy=np.__version__, scipy=scipy_version, seed=args.seed,
                  slsqp_initial=comparison["slsqp_initial"],
                  restarts=restart_statistics(comparison["start_delays"]),
                  sensitivity=saturation_probe(inputs, limits, comparison["slsqp"], ids.index("034")),
                  convexity=convexity_trial(inputs, limits, args.pairs, args.seed))
    serialized = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized, encoding="utf-8")
    print(serialized, end="")


if __name__ == "__main__":
    main()
