"""Compare zero offsets, MAXBAND and multistart SLSQP on a shared delay objective."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

import numpy as np
from scipy import __version__ as scipy_version
from scipy.optimize import minimize

from linear_maxband import solve_maxband_milp
from non_linear_webster import build_constraints, objective

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "results" / "optimizer_input.json"
HISTORICAL_INPUT = ROOT / "results" / "optimizer_input_v3.json"
HISTORICAL_SLSQP_START = (100.0, 57.0)


def example_data():
    """Original illustrative east-west corridor from Noah Benschine."""
    N = 4
    L = 8.0          # Lost time per cycle (seconds)
    p_platoon = 0.7  # Fraction of main-street arrivals in platoons

    # Arrival flows q (veh/hr) for [EB, WB, NB, SB] at each intersection
    q = np.array([
        [850, 700, 250, 220],
        [900, 750, 300, 280],
        [880, 800, 200, 240],
        [820, 780, 260, 230],
    ], dtype=float)

    # Saturation flows s (veh/hr) for [EB, WB, NB, SB]
    s = np.full((N, 4), 1800.0)

    # Travel times between adjacent intersections (length N - 1)
    travel_time = np.array([28.0, 32.0, 25.0])

    return (q, s, N, travel_time, L, p_platoon), [str(i + 1) for i in range(N)], {}


def corridor_data(path):
    """Map the north-to-south pipeline export to the solver's directional columns."""
    return unpack_corridor(json.loads(path.read_bytes()))


def unpack_corridor(data):
    lights = data["lights"]
    ids = [light["id"] for light in lights]
    links = data["links"]
    if [(link["frm"], link["to"]) for link in links] != list(zip(ids, ids[1:])):
        raise ValueError("Travel times must follow the light order")
    directions = ("SB", "NB", "EB", "WB")
    q, s = (np.array([[light[k][d] for d in directions] for light in lights], float)
            for k in ("q", "s"))
    travel = np.array([link["tau_s"] for link in links])
    lost = np.array([light["L_s"] for light in lights])
    if not (np.all((q > 0) & (q < s)) and np.all(lost > 0) and np.all(travel > 0)):
        raise ValueError("Expected positive travel times, lost times and flows below saturation")
    param = data["params"]
    limits = dict(C_min=param["C_min_s"], C_max=param["C_max_s"],
                  g_min=param["g_min_s"], x_max=param["x_max"])
    return (q, s, len(ids), travel, lost, param["p"]), ids, limits


def feasible_timing(x, bounds, constraints):
    return (np.isfinite(x).all() and np.all(bounds.lb - 1e-7 <= x)
            and np.all(x <= bounds.ub + 1e-7)
            and np.all(constraints.A @ x <= constraints.ub + 1e-6))


def solve_slsqp(initial, inputs, bounds, constraints):
    return minimize(objective, initial, args=(inputs,), method="SLSQP",
                    bounds=bounds, constraints=[constraints],
                    options={"maxiter": 500, "ftol": 1e-8})


def run_comparison(inputs, limits, starts=100, seed=42, *, slsqp_start=None):
    q, s, n, travel, lost, share = inputs
    bounds, linear = build_constraints(q, s, lost, **limits)
    cycle, green, offsets, seconds, result = solve_maxband_milp(q, s, travel, lost, **limits)

    def record(x, elapsed):
        if not feasible_timing(x, bounds, linear):
            raise ValueError("Solver returned an infeasible plan")
        return dict(delay_veh_h_per_h=float(objective(x, inputs)), seconds=elapsed,
                    cycle_s=float(x[0]), green_s=x[1:n+1].tolist(),
                    offsets_s=(x[n+1:] * x[0]).tolist())

    band = record(np.r_[cycle, green, offsets], seconds)
    band["bandwidth_s"] = (result.x[1:3] * cycle).tolist()
    # Use one feasible cycle and split vector for every start. Only offsets change.
    base = np.r_[cycle, green, np.zeros(n)]
    fixed, _ = build_constraints(q, s, lost, **limits)
    fixed.ub[n+1:] = 0
    begin = time.perf_counter()
    uncoordinated = solve_slsqp(base, inputs, fixed, linear)
    if not uncoordinated.success:
        raise RuntimeError(f"Zero-offset optimization failed: {uncoordinated.message}")
    zero = record(uncoordinated.x, time.perf_counter() - begin)

    if slsqp_start is not None:
        start_cycle, start_green = slsqp_start
        base[:n+1] = np.r_[start_cycle, np.full(n, start_green)]
    rng = np.random.default_rng(seed)
    begin = time.perf_counter()
    best = None
    scores = []
    for _ in range(starts):
        x = base.copy()
        x[n+2:] = rng.random(n-1)
        run = solve_slsqp(x, inputs, bounds, linear)
        ok = run.success and feasible_timing(run.x, bounds, linear) and np.isfinite(run.fun)
        scores.append(float(run.fun) if ok else None)
        if ok and (best is None or run.fun < best.fun):
            best = run
    if best is None:
        raise RuntimeError("No feasible SLSQP start converged")
    nonlinear = record(best.x, time.perf_counter() - begin)
    return dict(platoon_share=share, starts=starts, seed=seed, zero_offsets=zero,
                maxband=band, slsqp=nonlinear, start_delays=scores,
                slsqp_initial=dict(cycle_s=float(base[0]), green_s=base[1:n+1].tolist()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--input", type=Path, help="Pipeline optimizer_input.json (default: v4 archive)")
    group.add_argument("--historical", "--report", action="store_true", dest="historical",
                       help="Run the historical v3 inputs with the documented SLSQP starts")
    group.add_argument("--example", action="store_true", help="Use the original synthetic example")
    parser.add_argument("--starts", type=int)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, help="Save plans and per-start scores as JSON")
    args = parser.parse_args()
    starts = args.starts if args.starts is not None else (10 if args.example else 100)
    if starts <= 0:
        parser.error("--starts must be positive")
    provenance = dict(numpy=np.__version__, scipy=scipy_version)
    if args.example:
        inputs, ids, limits = example_data()
        label = "Synthetic example"
    else:
        input_path = HISTORICAL_INPUT if args.historical else args.input or DEFAULT_INPUT
        content = input_path.read_bytes().replace(b"\r\n", b"\n")
        data = json.loads(content)
        inputs, ids, limits = unpack_corridor(data)
        label = input_path.name
        provenance.update(dataset_version=data.get("dataset_version"),
                          input_sha256=sha256(content).hexdigest())
    print(f"{label} | two-phase formula | fixed platoon share {inputs[-1]:.0%}")
    slsqp_start = HISTORICAL_SLSQP_START if args.historical else None
    report = run_comparison(inputs, limits, starts, args.seed, slsqp_start=slsqp_start)
    report.update(dataset=label, light_order=ids, provenance=provenance)
    print(f"{'Method':<16} {'Delay (veh-h/h)':>16} {'Cycle (s)':>11} {'Runtime (s)':>13}")
    for name, key in (("Zero offsets", "zero_offsets"), ("MAXBAND", "maxband"), ("SLSQP", "slsqp")):
        row = report[key]
        print(f"{name:<16} {row['delay_veh_h_per_h']:16.2f} {row['cycle_s']:11.2f} {row['seconds']:13.4f}")
    valid = sum(d is not None for d in report["start_delays"])
    print(f"Converged feasible SLSQP starts: {valid}/{starts}. All delays are formula estimates.")
    if args.output:
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
