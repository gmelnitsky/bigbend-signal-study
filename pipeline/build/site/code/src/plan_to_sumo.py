"""Compile canonical timing plans into SUMO programs and directional green windows.

The plan's offset is the start of the Big Bend block. It precedes a through
green when the County ring sequence starts with a protected left.
"""
import sys
import tomllib

from common import ROOT, SUMO, corridor, tls_map, tls_links
import nema
import plans

DIRECTIONS = ("NB", "SB", "EB", "WB")
MOVE = {"s": "T", "r": "R", "R": "R", "l": "L", "L": "L", "t": "L"}


def _two_phase(light, params, cycle, green):
    timing = light.get("timing")
    ym = timing["yellow_main_s"] if timing else params["yellow_s"]
    rm = timing["all_red_main_s"] if timing else params["all_red_s"]
    ys = timing["yellow_side_s"] if timing else ym
    rs = timing["all_red_side_s"] if timing else rm
    side_green = cycle - ym - rm - ys - rs - green
    if min(green, side_green) <= 0:
        raise ValueError(f"{light['id']}: nonpositive green in the two-phase program")
    def colors(directions, color):
        return {(d, m): ("g" if m == "L" and color == "G" else color)
                for d in directions for m in "LTR"}
    return [(green, colors(("NB", "SB"), "G")), (ym, colors(("NB", "SB"), "y")), (rm, {}),
            (side_green, colors(("EB", "WB"), "G")), (ys, colors(("EB", "WB"), "y")), (rs, {})]


def compiled_programs(plan, cor=None):
    """Return the movement states used by SUMO and the saved-plan browser demo."""
    cor = corridor() if cor is None else cor
    plans.check(plan, cor)
    config = tomllib.loads((ROOT / "config/corridor.toml").read_text(encoding="utf-8")).get("sumo", {})
    params = cor["params"]
    programs = {}
    for light in cor["lights"]:
        lid = light["id"]
        values = plan["lights"][lid]
        cycle = values.get("C", plan["C"])
        green = values["g_main"]
        timing = light.get("timing")
        if params["signal_program"] == "nema" and timing:
            phases, splits, main, left, sat, x = nema.phase_inputs(light, params, plan.get("phase_allocation") == "nominal")
            intervals = nema.build(phases, splits, main, cycle, green + timing["clearance_main_s"], left, sat, x)
        else:
            intervals = _two_phase(light, params, cycle, green)
        # Round cumulative endpoints so all lights with the same requested
        # cycle retain exactly the same cycle in the XML.
        elapsed = 0.0
        previous = 0
        phases = []
        for duration, states in intervals:
            elapsed += duration
            end = round(elapsed * 1000)
            if end == previous:
                continue
            colors = {}
            for d in DIRECTIONS:
                for m in "LTR":
                    state = states.get((d, m), "r")
                    colors[d + m] = "s" if config.get("right_on_red") and m == "R" and state == "r" else state
            phases.append({"duration_ms": end - previous, "colors": colors})
            previous = end
        if previous != round(cycle * 1000):
            raise ValueError(f"{lid}: phase durations do not sum to the plan cycle")
        programs[lid] = {"cycle_ms": previous, "offset_ms": round((values["offset_s"] % cycle) * 1000) % previous,
                         "phases": phases}
    return programs


def write(plan, output=None):
    """Write one static SUMO program per light, using its controlled-link order."""
    programs = compiled_programs(plan)
    mapping = tls_map()
    out = ["<additional>"]
    for lid, program in programs.items():
        tls = mapping[lid]["tls"]
        links = sorted(tls_links(tls), key=lambda row: row[0])
        out.append(f'  <tlLogic id="{tls}" type="static" programID="plan" offset="{program["offset_ms"] / 1000:.3f}">')
        for phase in program["phases"]:
            state = "".join(phase["colors"][direction + MOVE[turn]] for _, _, _, direction, turn in links)
            out.append(f'    <phase duration="{phase["duration_ms"] / 1000:.3f}" state="{state}"/>')
        out.append("  </tlLogic>")
    out.append("</additional>")
    path = output if output is not None else SUMO / "plans" / f"{plan['name']}.tls.add.xml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    for name in sys.argv[1:] or sorted(p.stem for p in plans.PLANS.glob("*.json")):
        print("wrote", write(plans.load(name)))
