"""Study 1 compares the formula stand-in with simulation-in-the-loop search.

The prediction check and search use the training route and driving draws.
run_sumo.py scores the two saved plans on a separate paired evaluation set.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import statistics
from tempfile import TemporaryDirectory
import time

import numpy as np
from scipy.optimize import minimize
from scipy.stats import spearmanr

from common import BUILD, corridor
import formula
import plans
import plan_to_sumo
import run_sumo

OUT = BUILD / "study1"


def plan_from(cor, cycle, greens, offsets, name, source):
    return dict(name=name, source=source, C=float(cycle),
                lights={light["id"]: dict(g_main=float(green), offset_s=float(offset % cycle))
                        for light, green, offset in zip(cor["lights"], greens, offsets)})


def training_delay(plan, scenarios, executor=None):
    run_sumo.RUNS.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="study1-", dir=run_sumo.RUNS) as temporary:
        root = Path(temporary)
        program = plan_to_sumo.write(plan, output=root / "plan.add.xml")
        def run(scenario):
            return run_sumo.run_one(plan["name"], scenario, program=program, out=root / str(scenario["route_seed"]), diagnostics=False)
        rows = list(executor.map(run, scenarios)) if executor is not None else [run(scenario) for scenario in scenarios]
    return statistics.mean(row["delay_veh_h_per_h"] for row in rows), sum(row["teleports"] for row in rows)


def prediction(cor, count, scenarios):
    rng = np.random.default_rng(7)
    draws = [formula.sample(cor, rng) for _ in range(count)]
    def compare(item):
        index, (C, g, o) = item
        candidate = plan_from(cor, C, g, o, f"_study1_prediction_{index}", "Study 1 prediction sample")
        simulated, teleports = training_delay(candidate, scenarios)
        row = dict(sample=index, cycle_s=C, formula_delay=formula.evaluate(cor, C, g, o),
                   sumo_delay=simulated, teleports=teleports)
        print(f"  prediction {index}/{count}: {row['formula_delay']:.1f} formula, {simulated:.1f} SUMO", flush=True)
        return row
    with ThreadPoolExecutor(max_workers=min(count, 6, os.cpu_count() or 1)) as executor:
        return list(executor.map(compare, enumerate(draws, 1)))


def search(cor, budget, scenarios):
    ids = [light["id"] for light in cor["lights"]]
    n = len(ids)
    start = plans.load("formula-optimum-standin")
    limits = list(formula._limits(cor))
    lo, hi = formula._cycle_bounds(cor, limits)
    C0 = start["C"]
    z0 = np.array([C0, *(start["lights"][i]["g_main"] for i in ids),
                   *(start["lights"][i]["offset_s"] / C0 for i in ids[1:])])
    history = []
    best = None
    begin = time.perf_counter()
    with ThreadPoolExecutor(max_workers=len(scenarios)) as executor:
        def objective(z):
            nonlocal best
            C = float(np.clip(z[0], lo, hi))
            g = list(z[1:1+n])
            o = [0.0, *((float(w) % 1) * C for w in z[1+n:])]
            violation = float(min(formula.constraints(cor, C, g)))
            row = dict(evaluation=len(history)+1, cycle_s=C, sumo_delay=None, status="infeasible", launches=0, teleports=0)
            if violation < -1e-7:
                score = 1e4 - violation
            else:
                candidate = plan_from(cor, C, g, o, "study1-sumo-loop", "Nelder–Mead on training SUMO draws from the formula stand-in")
                score, teleports = training_delay(candidate, scenarios, executor)
                row.update(sumo_delay=score, status="scored", launches=len(scenarios), teleports=teleports)
                if best is None or score < best[0]:
                    best = score, candidate
            row["seconds"] = round(time.perf_counter() - begin, 2)
            history.append(row)
            score_text = f"{score:.2f} veh-h/h" if row["sumo_delay"] is not None else "infeasible"
            print(f"  search {len(history)}/{budget}: {score_text}", flush=True)
            return score

        simplex = [z0]
        # Start from feasible split perturbations in the available direction.
        point = z0.copy()
        point[0] = min(hi, C0 + 8) if C0 < hi - 1 else max(lo, C0 - 8)
        for j, (low, high) in enumerate(formula._green_ranges(limits, point[0]), 1):
            point[j] = np.clip(point[j], low, high)
        simplex.append(point)
        for j, (low, high) in enumerate(formula._green_ranges(limits, C0), 1):
            point = z0.copy()
            direction = 1 if high - point[j] >= point[j] - low else -1
            point[j] = np.clip(point[j] + 4 * direction, low, high)
            simplex.append(point)
        for j in range(1+n, len(z0)):
            point = z0.copy()
            point[j] += 0.08
            simplex.append(point)
        minimize(objective, z0, method="Nelder-Mead",
                 options=dict(maxfev=budget, initial_simplex=np.array(simplex), xatol=1e-2, fatol=0.5))
    if best is None:
        raise RuntimeError("Study 1 search produced no feasible SUMO candidate.")
    plans.check(best[1], cor, optimizer_candidate=True)
    plans.save(best[1])
    return history, best[0]


def _csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def figures(rows, history):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(5, 4))
    ax.scatter([row["formula_delay"] for row in rows], [row["sumo_delay"] for row in rows], s=18)
    ax.set(xlabel="Formula delay (veh-h/h)", ylabel="Training SUMO delay (veh-h/h)",
           title="Study 1 · Formula prediction")
    fig.tight_layout()
    fig.savefig(OUT / "prediction.png", dpi=150)
    plt.close(fig)
    scored = [row for row in history if row["sumo_delay"] is not None]
    fig, ax = plt.subplots(figsize=(5, 3.5))
    ax.step([row["evaluation"] for row in scored], np.minimum.accumulate([row["sumo_delay"] for row in scored]), where="post")
    ax.set(xlabel="Objective calls", ylabel="Best training delay (veh-h/h)", title="Study 1 · Simulator search")
    fig.tight_layout()
    fig.savefig(OUT / "convergence.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-random", type=int, default=30)
    parser.add_argument("--budget", type=int, default=120)
    args = parser.parse_args()
    if min(args.n_random, args.budget) < 1:
        parser.error("sample count and budget must be positive")
    OUT.mkdir(parents=True, exist_ok=True)
    cor = corridor()
    scenarios = run_sumo.demand()["training"]
    begin = time.perf_counter()
    rows = prediction(cor, args.n_random, scenarios)
    elapsed_prediction = time.perf_counter() - begin
    values = [row["formula_delay"] for row in rows], [row["sumo_delay"] for row in rows]
    rho = float(spearmanr(*values).statistic) if len(rows) > 2 and all(len(set(v)) > 1 for v in values) else None
    begin = time.perf_counter()
    history, best = search(cor, args.budget, scenarios)
    elapsed_search = time.perf_counter() - begin
    _csv(OUT / "prediction.csv", rows)
    _csv(OUT / "optimization.csv", history)
    summary = dict(
        prediction=dict(n_plans=len(rows), spearman=rho, seconds=round(elapsed_prediction, 2), sumo_launches=len(rows)*len(scenarios)),
        sumo_loop=dict(evaluations=len(history), infeasible_calls=sum(row["status"] != "scored" for row in history),
                       sumo_launches=sum(row["launches"] for row in history), best_training_delay=best,
                       seconds=round(elapsed_search, 2), plan="plans/study1-sumo-loop.json"),
        formula_optimizer=plans.load("formula-optimum-standin")["optimizer"],
        training_draws=scenarios,
    )
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    figures(rows, history)
    print(f"Study 1 search finished with {summary['sumo_loop']['sumo_launches']} training SUMO launches.")


if __name__ == "__main__":
    main()
