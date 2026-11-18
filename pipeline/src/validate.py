"""Compare simulated stop-line crossings against the composite County counts.

Targets also inform demand and interior balancing, so this is an in-sample
volume-fit check. It reads only the seeds selected in the current result.
"""
import json
import math
import statistics
import sys

from common import BUILD, SUMO, corridor


def main(plan="county-current"):
    result = json.loads((BUILD / "results_summary.json").read_text(encoding="utf-8"))[plan]
    dem = json.loads((SUMO / "demand.json").read_text(encoding="utf-8"))
    hours = dem["measure_s"] / 3600
    rows = []
    runs = [json.loads((BUILD / "runs" / plan / f"route{seed}" / "metrics.json").read_text(encoding="utf-8"))
            for seed in result["route_seeds"]]
    entries = {flow["id"] for flow in dem["flows"]}
    for light in corridor()["lights"]:
        lid = light["id"]
        for direction, approach in light["approaches"].items():
            target = approach["q_vph"]
            sim = statistics.mean(run["stop_line"][f"{lid}:{direction}"] for run in runs) / hours
            percent = 100 * (sim - target) / target if target else None
            geh = math.sqrt(2 * (sim - target)**2 / (sim + target)) if sim + target > 0 else 0.0
            kind = "entry" if f"{lid}_{direction}" in entries else "interior"
            rows.append(dict(light=lid, name=light["name"], approach=direction, kind=kind, target_vph=round(target),
                             sim_vph=round(sim, 1), pct_error=round(percent, 1) if percent is not None else None,
                             geh=round(geh, 2), target_source=approach["q_source"], target_ref=approach["q_ref"]))
    (BUILD / "validation.json").write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    print(f"Volume fit ({plan}, {len(runs)} matched draws, stop-line crossings)")
    for row in rows:
        print(f"  {row['light']} {row['name']:16s} {row['approach']} {row['kind']:8s}"
              f" {row['target_vph']:5d} counted {row['sim_vph']:7.1f} simulated  GEH {row['geh']:.2f}")
    print(f"{sum(row['geh'] < 5 for row in rows)}/{len(rows)} approaches with GEH < 5")


if __name__ == "__main__":
    main(*sys.argv[1:])
