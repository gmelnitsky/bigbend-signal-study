"""Canonical timing-plan format + baseline generators + readers for outside formats.

Plan JSON (plans/<name>.json):
{ "name": str, "source": str, "C": float (common cycle, s),
  "lights": { "<County id>": { "g_main": float (s), "offset_s": float (s), "C": float (optional per-light cycle) } },
  "phase_allocation": "demand" | "nominal" (optional), "notes": str }
g_main is effective Big Bend green. Side green is C - L_i - g_main.
offset_s is the start of the Big Bend block in the shared clock.

The ONLY place that knows Michael + Noah's output format is `from_their_format()` below.
"""
import argparse
import json
import math
import re
import sys
import time
import tomllib
from common import ROOT, SUMO, corridor
import formula

PLANS = ROOT/"plans"


def check(plan, cor, *, optimizer_candidate=False):
    name = plan["name"]
    if not re.fullmatch(r"[\w-]+", name):
        raise ValueError(f"Invalid plan name: {name!r}")
    if set(plan["lights"]) != {light["id"] for light in cor["lights"]}:
        raise ValueError(f"{name}: expected one plan entry per corridor light")
    if plan.get("phase_allocation", "demand") not in ("demand", "nominal"):
        raise ValueError(f"{name}: invalid phase allocation")
    if not math.isfinite(plan["C"]) or plan["C"] <= 0:
        raise ValueError(f"{name}: expected a positive common cycle")
    for light in cor["lights"]:
        lid = light["id"]
        values = plan["lights"][lid]
        C = values.get("C", plan["C"])
        g = values["g_main"]
        if not all(math.isfinite(v) for v in (C, g, values["offset_s"])) or not 0 < g < C - formula.light_L(cor, light):
            raise ValueError(f"{name}, {lid}: check cycle, green and offset (in seconds)")
        main_min, side_min = formula._phase_minima(cor, light)
        if g < main_min - 1e-7 or C - formula.light_L(cor, light) - g < side_min - 1e-7:
            raise ValueError(f"{name}, {lid}: the green split cannot accommodate the minimum phase times")
        if optimizer_candidate and C != plan["C"]:
            raise ValueError(f"{name}, {lid}: the optimizer requires a common cycle")
    if optimizer_candidate:
        cycle = plan["C"]
        greens = [plan["lights"][light["id"]]["g_main"] for light in cor["lights"]]
        params = cor["params"]
        if not params["C_min_s"] <= cycle <= params["C_max_s"] or min(formula.constraints(cor, cycle, greens)) < -1e-7:
            raise ValueError(f"{name}: the candidate violates the cycle, green or saturation constraints")


def save(plan):
    PLANS.mkdir(exist_ok=True)
    (PLANS/f"{plan['name']}.json").write_text(json.dumps(plan, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    return plan


def load(name):
    if not re.fullmatch(r"[\w-]+", name):
        raise ValueError(f"Invalid plan name: {name!r}")
    return json.loads((PLANS/f"{name}.json").read_text(encoding="utf-8"))


def _ys(cor):
    out = []
    for l in cor["lights"]:
        A = l["approaches"]
        out.append((max(A[d]["q_vph"]/A[d]["s_vph"] for d in ("NB", "SB")), max(A[d]["q_vph"]/A[d]["s_vph"] for d in ("EB", "WB"))))
    return out


def _L(l, cor):
    return formula.light_L(cor, l)


def webster_cycle(L, Y, P):
    if Y >= 1:
        return P["C_max_s"]
    return min(max((1.5*L+5)/(1-Y), P["C_min_s"]), P["C_max_s"])


def webster_per_light(cor):
    """Each light on its own Webster cycle and splits, no coordination (offsets 0)."""
    P = cor["params"]; L = P["L_s"]; lights = {}
    for l, (ym, ys) in zip(cor["lights"], _ys(cor)):
        Li = _L(l, cor); C = webster_cycle(Li, ym+ys, P); g = (C-Li)*ym/(ym+ys)
        lights[l["id"]] = dict(g_main=round(g, 2), offset_s=0.0, C=round(C, 2))
    Cs = [v["C"] for v in lights.values()]
    return dict(name="webster-per-light", source="baseline: Webster (1958) cycle + splits per light, uncoordinated",
                C=max(Cs), lights=lights, L_s=L, notes="per-light cycles; offsets 0")


def webster_common(cor):
    """Common cycle = largest Webster cycle; Webster splits; offsets 0 (input to coordination tools)."""
    P = cor["params"]; L = P["L_s"]; ys = _ys(cor)
    C = max(webster_cycle(_L(l, cor), ym+yss, P) for l, (ym, yss) in zip(cor["lights"], ys))
    lights = {l["id"]: dict(g_main=round((C-_L(l, cor))*ym/(ym+yss), 2), offset_s=0.0) for l, (ym, yss) in zip(cor["lights"], ys)}
    return dict(name="webster-common", source="baseline: common Webster cycle, Webster splits, offsets 0", C=round(C, 2),
                lights=lights, L_s=L, notes="")


def equal_split(cor):
    P = cor["params"]; L = P["L_s"]; C = webster_common(cor)["C"]
    lights = {l["id"]: dict(g_main=round((C-_L(l, cor))/2, 2), offset_s=0.0) for l in cor["lights"]}
    return dict(name="equal-split", source="baseline: equal green to main and side, common Webster cycle, offsets 0",
                C=C, lights=lights, L_s=L, notes="")


def estimated_current(cor):
    a = tomllib.load(open(ROOT/"config/assumptions.toml", "rb"))["current_timing"]
    L = cor["params"]["L_s"]; C = a["C_s"]
    lights = {l["id"]: dict(g_main=round((C-L)*a["main_share"], 2), offset_s=0.0) for l in cor["lights"]}
    return dict(name="estimated-current", source=f"ASSUMED placeholder ({a['evidence']})", C=C, lights=lights, L_s=L,
                notes="replace with stopwatch or County timing sheets")


def county_current(cor):
    """Fixed-time baseline based on County settings with demand-adjusted left splits."""
    T = [l["timing"] for l in cor["lights"]]
    if not all(T):
        return None
    C = T[0]["C_s"]; ref = T[0]["main_start_s"]
    if any(t["C_s"] != C for t in T):
        raise ValueError("County baseline requires a shared cycle for the selected pattern.")
    lights = {l["id"]: dict(g_main=t["g_main_s"], offset_s=round((t["main_start_s"]-ref) % C, 2)) for l, t in zip(cor["lights"], T)}
    return dict(name="county-current", source=f"County-derived fixed-time approximation, pattern {T[0]['pattern']} (demand-adjusted splits)",
                C=C, lights=lights, L_s=cor["params"]["L_s"],
                notes="Sheet offset interpreted as nominal through-green start. Translation and adaptive operation are unverified in the field.")


def formula_plan(cor, name, source, starts, **fixed):
    begin = time.perf_counter()
    result = formula.optimize(cor, starts=starts, **fixed)
    lights = {light["id"]: dict(g_main=g, offset_s=o % result["C"])
              for light, g, o in zip(cor["lights"], result["g_main"], result["offsets"])}
    return dict(name=name, source=source, C=result["C"], lights=lights,
                optimizer={"objective": result["total_veh_h"], "starts": starts,
                           "successful_starts": result["n_success"], "evaluations": result["evaluations"],
                           "seconds": round(time.perf_counter() - begin, 2)})


def sumo_coordinated(cor):
    """SUMO's built-in tlsCoordinator.py: Webster common-cycle splits + green-wave offsets computed by SUMO from the routes."""
    import subprocess, os, xml.etree.ElementTree as ET
    from common import sumo_home
    import plan_to_sumo
    base = webster_common(cor); base["name"] = "_tmp_webster"; plan_to_sumo.write(base)
    tool = sumo_home() / "tools/tlsCoordinator.py"
    out = SUMO/"plans"/"_coord.add.xml"
    env = dict(os.environ, SUMO_HOME=str(tool.parents[1]))
    subprocess.run([sys.executable, str(tool), "-n", "net.net.xml", "-r", "routes.rou.xml",
                    "-a", "plans/_tmp_webster.tls.add.xml", "-o", "plans/_coord.add.xml"],
                   cwd=SUMO, check=True, env=env, stdout=subprocess.DEVNULL)
    from common import tls_map
    rev = {v["tls"]: k for k, v in tls_map().items()}
    offs = {rev[e.get("id")]: float(e.get("offset")) for e in ET.parse(out).getroot().iter("tlLogic") if e.get("id") in rev}
    ids = [l["id"] for l in cor["lights"]]; C = base["C"]; o0 = offs[ids[0]]
    lights = {i: dict(g_main=base["lights"][i]["g_main"], offset_s=round((offs[i]-o0) % C, 2)) for i in ids}
    return dict(name="sumo-coordinated", source="baseline: SUMO tlsCoordinator.py offsets on the common Webster plan",
                C=C, lights=lights, L_s=base["L_s"], notes="SUMO built-in green-wave coordination")


def from_their_format(path):
    """Adapter for Michael + Noah's plan files. FORMAT UNKNOWN YET: fill this in when their format arrives.
    Expected to return a plan dict in the canonical format above."""
    raise NotImplementedError("Waiting for Michael + Noah's plan-file format")


def formula_score(cor, plan):
    """Separate the valid surrogate scores from unsupported or saturated plans."""
    if any("C" in v and v["C"] != plan["C"] for v in plan["lights"].values()):
        return None, "Different cycles"
    values = [plan["lights"][light["id"]] for light in cor["lights"]]
    value, details = formula.evaluate(cor, plan["C"], [v["g_main"] for v in values],
                                      [v["offset_s"] for v in values], detail=True,
                                      nominal=plan.get("phase_allocation") == "nominal")
    if any(row["x"] >= 0.999 for row in details):
        return None, "Outside formula range"
    return value, ""


def formula_delay(cor, plan):
    return formula_score(cor, plan)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--starts", type=int, default=30)
    args = parser.parse_args()
    if args.starts < 1:
        parser.error("--starts must be positive")
    cor = corridor()
    have_timing = all(l.get("timing") for l in cor["lights"])
    reference = webster_common(cor)
    baseline = county_current(cor) if have_timing else estimated_current(cor)
    candidates = [equal_split(cor), webster_per_light(cor), reference, baseline]
    if have_timing and cor["params"]["signal_program"] == "nema":
        candidates.append(dict(baseline, name="county-nominal", phase_allocation="nominal",
                               source="County-derived fixed-time sensitivity, nominal phase splits with the same block offsets"))
    if (SUMO/"routes.rou.xml").exists():
        candidates.append(sumo_coordinated(cor))
    full = formula_plan(cor, "formula-optimum-standin", "Formula stand-in, multistart SLSQP with variable cycle", args.starts)
    candidates.append(full)
    C = reference["C"]
    g = [reference["lights"][light["id"]]["g_main"] for light in cor["lights"]]
    if min(formula.constraints(cor, C, g)) < -1e-7:
        raise ValueError("The common Webster plan must be feasible for the fixed-cycle ablations.")
    candidates.extend([
        formula_plan(cor, "formula-splits-only", "Formula splits at the common Webster cycle and zero offsets", args.starts,
                     cycle=C, offsets=[0.0] * len(g)),
        formula_plan(cor, "formula-offsets-only", "Formula offsets at the common Webster cycle and splits", args.starts,
                     cycle=C, greens=g),
        formula_plan(cor, "formula-splits-offsets", "Formula splits and offsets at the common Webster cycle", args.starts, cycle=C),
    ])
    for plan in candidates:
        check(plan, cor, optimizer_candidate=plan["name"].startswith("formula-"))
        save(plan)
        value, status = formula_score(cor, plan)
        print(f"{plan['name']:24s} C={plan['C']:6.1f}  formula: {status if value is None else f'{value:.2f} veh-h/h'}")
    (SUMO.parent / "baseline_plans.json").write_text(json.dumps([p["name"] for p in candidates], indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
