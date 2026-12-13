"""Webster and platoon delay for the County phase sequence.

Lights run north to south. A plan's offset is the start of its Big Bend block.
The progression term uses the directional through-green windows within that block.
"""
from functools import lru_cache

import numpy as np
from scipy.optimize import minimize

import nema

H = 3600.0
MAIN = ("NB", "SB")
SIDE = ("EB", "WB")


def webster_terms(C, g, q_vph, s_vph):
    q, s = q_vph / H, s_vph / H
    lam = g / C
    x = q / (lam * s) if lam > 0 else 9.9
    if x >= 0.999 or lam <= 0:
        return 1e3, 1e3, lam, x
    overflow = x ** 2 / (2 * q * (1 - x)) if q > 0 else 0.0
    return C * (1 - lam) ** 2 / (2 * (1 - lam * x)), overflow, lam, x


def _w_int(a, b, C, gd):
    gd = min(max(gd, 0.0), C)
    def primitive(t):
        cycles = int(np.floor(t / C))
        active_t = max(t - cycles * C, gd)
        return cycles * (C - gd) ** 2 / 2 + (active_t - gd) * (C - (active_t + gd) / 2)
    return primitive(b) - primitive(a)


def platoon_delay(phi, C, g_up, g_down):
    return _w_int(phi, phi + g_up, C, g_down) / g_up


def light_L(cor, light):
    timing = light.get("timing") or {}
    return timing["L_s"] if "L_s" in timing else cor["params"]["L_s"]


def _phase_minima(cor, light):
    timing = light.get("timing")
    if cor["params"].get("signal_program") != "nema" or not timing:
        return 0.0, 0.0
    return (timing["min_main_block_s"] - timing["clearance_main_s"],
            timing["min_side_block_s"] - timing["clearance_side_s"])


def _window_function(cor, light, nominal):
    timing = light.get("timing")
    if cor["params"].get("signal_program") != "nema" or not timing or "phases" not in timing:
        return lambda cycle, green: {direction: (0.0, max(green, 1e-6)) for direction in MAIN}
    inputs = nema.phase_inputs(light, cor["params"], nominal)
    min_main, min_side = _phase_minima(cor, light)
    lost = light_L(cor, light)

    @lru_cache(maxsize=1024)
    def windows(cycle, green):
        # SLSQP probes outside the constraints. Use physical windows from the
        # closest feasible split for those probes and enforce the bounds separately.
        feasible_cycle = max(cycle, min_main + min_side + lost)
        feasible_green = min(max(green, min_main), feasible_cycle - lost - min_side)
        return nema.through_windows(inputs, feasible_cycle, feasible_green + timing["clearance_main_s"])
    return windows


def evaluate(cor, C, g_main, offsets, detail=False, *, nominal=False, windows=None):
    """Total delay in vehicle-hours per hour for a common-cycle plan."""
    lights, links = cor["lights"], cor["links"]
    windows = windows or [_window_function(cor, light, nominal) for light in lights]
    through = [fn(C, green) for fn, green in zip(windows, g_main)]
    total, rows = 0.0, []
    for i, light in enumerate(lights):
        for direction, approach in light["approaches"].items():
            main = direction in MAIN
            green = g_main[i] if main else C - light_L(cor, light) - g_main[i]
            uniform, overflow, _, x = webster_terms(C, green, approach["q_vph"], approach["s_vph"])
            upstream = i - 1 if direction == "SB" else i + 1
            phi = None
            delay = uniform + overflow
            kind = "webster"
            if main and 0 <= upstream < len(lights):
                link = links[min(i, upstream)]
                upper = link.get("arrivals", {}).get(direction, {}).get("platoon_upper", 1.0)
                share = min(cor["params"]["p"], upper)
                start_from, length_from = through[upstream][direction]
                start_to, length_to = through[i][direction]
                phi = (offsets[upstream] + start_from + link["tau_s"] - offsets[i] - start_to) % C
                delay = (1 - share) * uniform + share * platoon_delay(phi, C, length_from, length_to) + overflow
                kind = "platoon"
            weighted = approach["q_vph"] * delay / H
            total += weighted
            if detail:
                rows.append(dict(light=light["id"], approach=direction, g=green, x=x,
                                 delay_s=delay, veh_h=weighted, kind=kind, phi=phi))
    return (total, rows) if detail else total


def _limits(cor):
    cap = cor["params"]["x_max"]
    for light in cor["lights"]:
        approaches = light["approaches"]
        min_main, min_side = _phase_minima(cor, light)
        g_min = cor["params"]["g_min_s"]
        main_ratio = max(approaches[d]["q_vph"] / approaches[d]["s_vph"] for d in MAIN) / cap
        side_ratio = max(approaches[d]["q_vph"] / approaches[d]["s_vph"] for d in SIDE) / cap
        yield light_L(cor, light), max(min_main, g_min), max(min_side, g_min), main_ratio, side_ratio


def _constraints(limits, C, greens):
    values = []
    for (lost, min_main, min_side, main_ratio, side_ratio), green in zip(limits, greens):
        side = C - lost - green
        values.extend((green - min_main, side - min_side, green - main_ratio * C, side - side_ratio * C))
    return np.array(values)


def constraints(cor, C, g_main):
    return _constraints(list(_limits(cor)), C, g_main)


def _green_ranges(limits, cycle):
    return [(max(min_main, main_ratio * cycle), cycle - lost - max(min_side, side_ratio * cycle))
            for lost, min_main, min_side, main_ratio, side_ratio in limits]


def _cycle_bounds(cor, limits):
    lo, hi = cor["params"]["C_min_s"], cor["params"]["C_max_s"]
    if any(a > b for a, b in _green_ranges(limits, hi)):
        raise ValueError("No feasible cycle at the configured maximum. Check demand and phase minima.")
    if all(a <= b for a, b in _green_ranges(limits, lo)):
        return lo, hi
    lower, upper = lo, hi
    for _ in range(40):
        mid = (lower + upper) / 2
        if all(a <= b for a, b in _green_ranges(limits, mid)):
            upper = mid
        else:
            lower = mid
    return upper, hi


def sample(cor, rng):
    limits = list(_limits(cor))
    C = rng.uniform(*_cycle_bounds(cor, limits))
    greens = [rng.uniform(lo, max(lo, hi)) for lo, hi in _green_ranges(limits, C)]
    return C, greens, [0.0, *rng.uniform(0, C, len(greens) - 1)]


def optimize(cor, starts=30, seed=0, *, cycle=None, greens=None, offsets=None):
    """Multistart SLSQP. Optional fixed coordinates provide the fixed-cycle comparisons."""
    n = len(cor["lights"])
    rng = np.random.default_rng(seed)
    limits = list(_limits(cor))
    windows = [_window_function(cor, light, False) for light in cor["lights"]]
    lo, hi = _cycle_bounds(cor, limits)
    if cycle is not None and not lo - 1e-7 <= cycle <= hi + 1e-7:
        raise ValueError("The requested fixed cycle is infeasible.")
    if greens is not None and (cycle is None or min(_constraints(limits, cycle, greens)) < -1e-7):
        raise ValueError("Fixed splits require a feasible fixed cycle.")

    def unpack(z):
        C = float(z[0])
        return C, list(map(float, z[1:1+n])), [0.0, *(float(w) * C for w in z[1+n:])]

    def objective(z):
        return evaluate(cor, *unpack(z), windows=windows)

    def feasible(z):
        return _constraints(limits, z[0], z[1:1+n])

    bounds = [(lo, hi) if cycle is None else (cycle, cycle)]
    bounds += [(0, None)] * n if greens is None else [(g, g) for g in greens]
    bounds += [(0, 1)] * (n - 1) if offsets is None else [(w, w) for w in offsets[1:]]
    best, n_success, evaluations = None, 0, 0
    for _ in range(starts):
        C0 = rng.uniform(lo, hi) if cycle is None else cycle
        g0 = [rng.uniform(a, max(a, b)) for a, b in _green_ranges(limits, C0)] if greens is None else greens
        w0 = list(rng.uniform(0, 1, n - 1)) if offsets is None else offsets[1:]
        z0 = [C0, *g0, *w0]
        r = minimize(objective, z0, method="SLSQP", bounds=bounds,
                     constraints=[{"type": "ineq", "fun": feasible}],
                     options={"maxiter": 400, "ftol": 1e-9})
        evaluations += r.nfev
        valid = np.isfinite(r.fun) and min(feasible(r.x)) >= -1e-7
        n_success += int(r.success and valid)
        candidate = (float(r.fun), r.x) if valid else (float(objective(z0)), z0)
        if best is None or candidate[0] < best[0]:
            best = candidate
    C, g, o = unpack(best[1])
    return dict(total_veh_h=best[0], C=C, g_main=g, offsets=o, n_success=n_success, evaluations=evaluations)
