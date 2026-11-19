"""corridor.json -> Michael + Noah's optimizer input.

THE ONLY FILE that knows their input format. Their format hasn't arrived, so this writes our proposed template:
  build/optimizer_input.json : lights (ordered N->S) with q (veh/h) and s (veh/h) per approach, links with tau (s), params
  build/optimizer_input.csv  : same per-approach numbers as a flat table, with a `source` column (measured/derived/assumed)
When their format arrives, change `write_theirs()` only.
"""
import sys, json, csv, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from common import BUILD, corridor
from formula import light_L


def template(cor):
    return dict(
        about="Big Bend Blvd, composite weekday 5-6 p.m. Main road = NB/SB. Units: veh/h and seconds.",
        schema_version=3,
        offset_reference="start of the Big Bend block on a common clock, before any leading left phases",
        phase_allocation="demand",
        dataset_version=cor["meta"]["version"], built=cor["meta"]["built"],
        lights=[dict(id=l["id"], name=l["name"], L_s=light_L(cor, l), phase_timing=l.get("timing"),
                     q={d: a["q_vph"] for d, a in l["approaches"].items()},
                     s={d: a["s_vph"] for d, a in l["approaches"].items()},
                     turn_share={d: a["turn_share"] for d, a in l["approaches"].items()},
                     lanes={d: a["lanes"] for d, a in l["approaches"].items()}) for l in cor["lights"]],
        links=[dict(frm=k["from"], to=k["to"], length_m=k["length_m"], speed_mps=k["speed_mps"],
                    tau_s=k["tau_s"], arrivals=k["arrivals"]) for k in cor["links"]],
        params={k: cor["params"][k] for k in ("p", "g_min_s", "C_min_s", "C_max_s", "x_max",
                                               "sat_flow_per_lane_vph", "signal_program")},
        platoon_direction="SB platoons run light i -> i+1 (north->south); NB platoons run i+1 -> i",
    )


def write_theirs(cor):
    """Placeholder: convert to Michael + Noah's format once known."""
    return None


def main():
    cor = corridor()
    json.dump(template(cor), open(BUILD/"optimizer_input.json", "w"), indent=1)
    with open(BUILD/"optimizer_input.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["light_id", "light", "approach", "q_vph", "s_vph", "lanes", "L_s", "q_source", "q_evidence"])
        for l in cor["lights"]:
            for d, a in l["approaches"].items():
                w.writerow([l["id"], l["name"], d, a["q_vph"], a["s_vph"], a["lanes"], light_L(cor, l), a["q_source"], a["q_evidence"]])
    write_theirs(cor)
    print("wrote build/optimizer_input.json and build/optimizer_input.csv")


if __name__ == "__main__":
    main()
