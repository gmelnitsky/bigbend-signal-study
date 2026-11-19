"""Tables + figures for the report (Data / Setup / Results / Study 1) -> build/report/.

Every table is regenerated from build/ outputs, so it always matches the current data and runs.
  provenance.md   every model input: value, measured / derived / assumed, evidence
  volumes.md      PM peak-hour volumes and turn shares per light and approach (+ lanes, effective s)
  timing.md       County PM timing (pattern, cycle, offset, phase splits) and its 2-phase reduction
  results.md      held-out delay, throughput, approach halts, congestion and formula status
  validation.md   in-sample stop-line volume fit
  study1.md       Study 1 summary (if run)
  figures: corridor.png, results.png, (study1 figures live in build/study1/)
"""
import json, sys, pathlib, tomllib
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from common import BUILD, ROOT, SUMO, corridor, sumo_binary, sumo_environment, tls_links, tls_map
import plans as P

OUT = BUILD/"report"

PLAN_LABELS = {
    "county-current": "County-derived, demand-adjusted",
    "county-nominal": "County-derived, nominal splits",
    "formula-optimum-standin": "Formula stand-in, variable cycle",
    "study1-sumo-loop": "Simulator search",
    "formula-splits-only": "Formula, splits only",
    "formula-offsets-only": "Formula, offsets only",
    "formula-splits-offsets": "Formula, splits and offsets",
    "sumo-coordinated": "SUMO coordination",
    "webster-common": "Webster, shared cycle",
    "webster-per-light": "Webster, per-light cycles",
    "equal-split": "Equal split",
}
RESULT_HEAD = ["plan", "cycle (s)", "delay (veh-h/h)", "arrivals/h", "approach halts/h", "formula (veh-h/h)"]
DIAGNOSTIC_HEAD = ["plan", "on road at end", "waiting to enter at end", "teleports", "max monitored queue (m)",
                   "NB travel (s)", "SB travel (s)"]
VOLUME_HEAD = ["intersection", "approach", "kind", "counted veh/h", "stop-line veh/h", "error %", "GEH"]
ABLATION_HEAD = ["reference plan", "comparison plan", "mean saving (veh-h/h)", "95% paired interval"]


def number(value, fmt=".1f"):
    return "—" if value is None else format(value, fmt)


def result_rows(cor, results):
    rows, diagnostics = [], []
    for name, stats in sorted(results.items(), key=lambda item: item[1]["delay_mean"]):
        plan = P.load(name)
        score, status = P.formula_score(cor, plan)
        label = PLAN_LABELS.get(name, name)
        cycles = [v.get("C", plan["C"]) for v in plan["lights"].values()]
        cycle_label = f"{min(cycles):.1f}–{max(cycles):.1f}" if min(cycles) != max(cycles) else f"{cycles[0]:.1f}"
        delay = number(stats["delay_mean"])
        if stats["delay_sd"] is not None:
            delay += f" ± {stats['delay_sd']:.1f}"
        rows.append([label, cycle_label, delay,
                     number(stats["throughput_vph_mean"], ".0f"), number(stats["halts_per_h_mean"], ".0f"),
                     status if score is None else number(score)])
        diagnostics.append([label, *(number(stats[f"{key}_mean"]) for key in
                            ("running_end", "waiting_end", "teleports", "max_approach_queue_m", "travel_nb_s", "travel_sb_s"))])
    return rows, diagnostics


def volume_rows(rows):
    return [[f"{r['name']} (#{r['light']})", r["approach"], r["kind"], r["target_vph"], number(r["sim_vph"]),
             number(r["pct_error"], "+.1f"), number(r["geh"], ".2f")] for r in rows]


def ablation_rows(evaluation):
    rows = []
    for contrast in evaluation["ablations"]:
        ci = contrast["ci95"]
        rows.append([PLAN_LABELS[contrast["reference"]], PLAN_LABELS[contrast["candidate"]],
                     number(contrast["mean_saving"], "+.2f"), f"[{ci[0]:+.2f}, {ci[1]:+.2f}]" if ci else "—"])
    return rows


def study_comparison(stats):
    interval = stats["ci95"]
    mean = stats["mean_saving"]
    pct = stats["pct_saving"]
    relative = f" ({pct:+.2f}%)" if pct is not None else ""
    sentence = f"Mean paired saving for simulator search was {mean:+.2f} veh-h/h{relative}."
    if interval is None:
        return sentence + " An interval requires at least two held-out draws."
    return sentence + f" The 95% paired interval was [{interval[0]:+.2f}, {interval[1]:+.2f}] veh-h/h."


def md_table(head, rows):
    s = "| " + " | ".join(head) + " |\n|" + "|".join("---" for _ in head) + "|\n"
    return s + "".join("| " + " | ".join(str(x) for x in r) + " |\n" for r in rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cor = corridor(); asm = tomllib.load(open(ROOT/"config/assumptions.toml", "rb"))
    # provenance
    rows = []
    for l in cor["lights"]:
        for d, A in l["approaches"].items():
            rows.append([f"{l['id']} {l['name']}", d, "volume q", f"{A['q_vph']:.0f} veh/h", A["q_source"], A["q_evidence"]])
            rows.append([f"{l['id']} {l['name']}", d, "turn shares L/T/R", "/".join(f"{A['turn_share'][k]:.2f}" for k in "LTR"),
                         A["turn_source"], A["turn_evidence"][:120]])
            rows.append([f"{l['id']} {l['name']}", d, "lanes", A["lanes"], A["lanes_source"], ""])
            rows.append([f"{l['id']} {l['name']}", d, "sat. flow s (model)", f"{A['s_vph']:.0f} veh/h", A["s_source"],
                         A.get("s_evidence", f"{A['lanes']} lanes x {cor['params']['sat_flow_per_lane_vph']}")])
        T = l.get("timing")
        if T:
            rows.append([f"{l['id']} {l['name']}", "-", "clearance-based lost time L", f"{T['L_s']} s", "derived", f"County sheet {T['sheet']} ({T['sheet_date']}), {T['lost_time_basis']}"])
            rows.append([f"{l['id']} {l['name']}", "-", "nominal sheet settings", f"C {T['C_s']} s, offset {T['offset_county_s']} s", "documented",
                         f"County pattern {T['pattern']} (PM weekday)"])
    for k in cor["links"]:
        rows.append([f"link {k['from']}->{k['to']}", "-", "length / speed / tau", f"{k['length_m']} m / {k['speed_mps']} m/s / {k['tau_s']} s",
                     f"{k['length_source']} / {k['speed_source']}", k["length_evidence"]])
    p = cor["params"]
    for key in ("g_min_s", "C_min_s", "C_max_s", "x_max"):
        rows.append(["model", "-", key, p[key], p["model_source"], asm["model"]["evidence"]])
    rows.append(["model", "-", "maximum p", p["p"], p["model_source"], "Capped by the upstream through contribution for each link and direction"])
    dem = json.load(open(BUILD/"sumo/demand.json"))
    for b in dem.get("balancing", []):
        rows.append([f"link {b['link']}", b["direction"], "mid-block balancing flow", f"{b['balance_vph']:+.0f} veh/h", b["source"], b["evidence"]])
        rows.append([f"link {b['link']}", b["direction"], "upstream through share ceiling", f"{b['platoon_upper']:.1%}", "derived",
                     "Upstream through volume retained after balancing divided by the downstream target"])
    for key in ("bay_m",):
        v = tomllib.load(open(ROOT/"config/corridor.toml", "rb")).get("network", {}).get(key)
        rows.append(["network", "-", "left-turn bay length", f"{v} m", "assumed", "typical urban 75-100 m; not measured"])
    (OUT/"provenance.md").write_text("# Input provenance\n\n" + md_table(["where", "approach", "input", "value", "source", "evidence"], rows))

    # volumes
    rows = [[f"{l['id']} {l['name']}", d, f"{A['q_vph']:.0f}", *(f"{A['turn_share'][k]:.2f}" for k in "LTR"), A["lanes"], f"{A['s_vph']:.0f}", A["q_source"]]
            for l in cor["lights"] for d, A in l["approaches"].items()]
    (OUT/"volumes.md").write_text(f"# PM peak hour ({cor['meta'].get('design_hour','')}) volumes\n\n" +
                                  md_table(["light", "approach", "veh/h", "L", "T", "R", "lanes", "s (model)", "source"], rows))
    # timing
    rows = []
    for l in cor["lights"]:
        T = l.get("timing")
        if T:
            rows.append([f"{l['id']} {l['name']}", T["sheet_date"], T["pattern"], T["C_s"], T["offset_county_s"],
                         " ".join(f"{k}:{v}" for k, v in sorted(T["splits"].items(), key=lambda kv: int(kv[0]))),
                         T["main_block_s"], T["side_block_s"], T["g_main_s"], T["L_s"]])
    (OUT/"timing.md").write_text("# County timing, PM pattern\n\n" + md_table(
        ["light", "sheet date", "pattern", "cycle", "offset", "phase splits (s)", "Big Bend block", "cross block", "g_main (2-phase)", "L"], rows))
    # results
    S = json.loads((BUILD/"results_summary.json").read_text(encoding="utf-8"))
    rows, diagnostics = result_rows(cor, S)
    (OUT/"results.md").write_text(
        "# SUMO plan comparison\n\n"
        f"Composite weekday 5–6 p.m. scenario, {S['county-current']['seeds']} paired held-out draws. "
        "Delay values show mean ± standard deviation across draws.\n\n" + md_table(RESULT_HEAD, rows)
        + "\n## Monitoring and travel times\n\n"
        "Queues and halts cover the monitored stop-line lanes. Through-corridor travel times use arrivals within the window and include entry wait.\n\n"
        + md_table(DIAGNOSTIC_HEAD, diagnostics), encoding="utf-8")
    V = json.loads((BUILD/"validation.json").read_text(encoding="utf-8"))
    (OUT/"validation.md").write_text(
        "# Stop-line volume fit\n\nCounts inform both demand and mid-block balancing. "
        "The rows show actual crossings averaged across the same held-out draws for the County-derived baseline.\n\n"
        + md_table(VOLUME_HEAD, volume_rows(V)), encoding="utf-8")
    training = json.loads((BUILD/"study1/summary.json").read_text(encoding="utf-8"))
    evaluation = json.loads((BUILD/"study1/evaluation.json").read_text(encoding="utf-8"))
    rho = number(training["prediction"]["spearman"], ".2f")
    prediction = training["prediction"]
    loop = training["sumo_loop"]
    rows = [[row["route_seed"], row["sumo_seed"], number(row["formula_delay"]), number(row["simulator_delay"]),
             number(row["saving"], "+.2f")] for row in evaluation["pairs"]]
    (OUT/"study1.md").write_text(
        "# Study 1 · Formula versus simulator search\n\n"
        f"Training Spearman correlation across {prediction['n_plans']} random feasible plans was {rho}. "
        f"The simulator search used {loop['evaluations']} objective calls, including {loop['infeasible_calls']} infeasible calls, "
        f"and {loop['sumo_launches']} SUMO launches in {loop['seconds']:.1f} seconds.\n\n"
        + study_comparison(evaluation) + "\n\n"
        + md_table(["route seed", "driving seed", "formula delay", "search delay", "paired saving"], rows)
        + "\n## Timing decisions\n\nPositive savings mean less SUMO delay for the comparison plan. "
        "The first four comparisons fix the cycle. The final comparison lets the formula retune the cycle, splits and offsets together. "
        "Each interval covers one paired comparison.\n\n" + md_table(ABLATION_HEAD, ablation_rows(evaluation)),
        encoding="utf-8")
    figures(cor, S)
    print("wrote", ", ".join(sorted(x.name for x in OUT.iterdir())))


def figures(cor, S):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    f, ax = plt.subplots(figsize=(4, 6))
    xs = [l["lon"] for l in cor["lights"]]; ys = [l["lat"] for l in cor["lights"]]
    ax.plot(xs, ys, "-", color="0.6"); ax.scatter(xs, ys, s=60, zorder=3)
    for l in cor["lights"]:
        A = l["approaches"]
        ax.annotate(f"{l['name']} (#{l['id']})\nNB {A['NB']['q_vph']:.0f} SB {A['SB']['q_vph']:.0f}\nEB {A['EB']['q_vph']:.0f} WB {A['WB']['q_vph']:.0f}",
                    (l["lon"], l["lat"]), xytext=(8, -4), textcoords="offset points", fontsize=7)
    for k, (a, b) in zip(cor["links"], zip(cor["lights"], cor["lights"][1:])):
        ax.annotate(f"{k['length_m']:.0f} m", ((a["lon"]+b["lon"])/2, (a["lat"]+b["lat"])/2), xytext=(-40, 0), textcoords="offset points", fontsize=7)
    ax.set_title("Big Bend Blvd corridor, PM peak (veh/h)", fontsize=9); ax.set_xticks([]); ax.set_yticks([])
    ax.set_xlim(min(xs)-0.004, max(xs)+0.012); f.tight_layout(); f.savefig(OUT/"corridor.png", dpi=150)
    plt.close(f)
    items = sorted(S.items(), key=lambda kv: kv[1]["delay_mean"])
    f, ax = plt.subplots(figsize=(8, 4.8))
    ax.barh([PLAN_LABELS.get(name, name) for name, _ in items], [stats["delay_mean"] for _, stats in items],
            xerr=[stats["delay_sd"] for _, stats in items] if items[0][1]["seeds"] > 1 else None,
            color=["#494949" if name.startswith("county-") else "#397487" for name, _ in items],
            error_kw={"ecolor": "#161616", "capsize": 3})
    ax.invert_yaxis()
    ax.set(xlabel="Held-out SUMO delay (vehicle-hours per hour)")
    ax.grid(axis="x", alpha=0.2)
    ax.set_axisbelow(True)
    f.tight_layout()
    f.savefig(OUT/"results.png", dpi=150)
    plt.close(f)
    time_space(cor, plt)


def recorded_greens(name, horizon):
    """Read the fixed-time states SUMO actually applies on its one-second clock."""
    mapping = tls_map()
    indices = {item["tls"]: {d: [idx for idx, _, _, direction, turn in tls_links(item["tls"])
                                 if direction == d and turn == "s"] for d in ("NB", "SB")}
               for item in mapping.values()}
    if any(not links for directions in indices.values() for links in directions.values()):
        raise ValueError("The time–space plot requires a through movement in each corridor direction.")
    windows = {tls: {"NB": [], "SB": []} for tls in indices}
    with TemporaryDirectory() as folder:
        root = pathlib.Path(folder)
        extra = root / "trace.add.xml"
        extra.write_text('<additional><timedEvent type="SaveTLSStates" dest="states.xml"/></additional>', encoding="utf-8")
        program = SUMO / "plans" / f"{name}.tls.add.xml"
        subprocess.run([sumo_binary("sumo"), "-n", str(SUMO / "net.net.xml"), "-a", f"{program},{extra}",
                        "--end", str(horizon), "--step-length", "1", "--no-step-log", "--duration-log.disable"],
                       cwd=root, env=sumo_environment(), check=True)
        for step in ET.parse(root / "states.xml").getroot().iter("tlsState"):
            tls, state = step.get("id"), step.get("state")
            if tls not in indices:
                continue
            time = int(float(step.get("time")))
            for direction, links in indices[tls].items():
                if all(state[i] == "G" for i in links):
                    spans = windows[tls][direction]
                    if spans and spans[-1][1] == time:
                        spans[-1][1] = time + 1
                    else:
                        spans.append([time, time + 1])
    return {lid: windows[item["tls"]] for lid, item in mapping.items()}


def time_space(cor, plt):
    positions = [0]
    travel = [0]
    for link in cor["links"]:
        positions.append(positions[-1] + link["length_m"])
        travel.append(travel[-1] + link["tau_s"])
    horizon = 260
    fig, axes = plt.subplots(2, 2, figsize=(9, 5.5), sharex=True, sharey=True, layout="constrained")
    for row, name in enumerate(("county-current", "study1-sumo-loop")):
        windows = recorded_greens(name, horizon)
        for col, direction in enumerate(("NB", "SB")):
            ax = axes[row, col]
            for position, light in zip(positions, cor["lights"]):
                for begin, end in windows[light["id"]][direction]:
                    ax.hlines(position, begin, end, color="#1b775e", linewidth=4)
            times = travel if direction == "SB" else [travel[-1] - value for value in travel]
            ax.plot([30 + value for value in times], positions, color="#474747", linewidth=1, linestyle="--")
            ax.set_title(f"{PLAN_LABELS[name]} · {direction}", fontsize=10)
            ax.set_yticks(positions, [light["name"] for light in cor["lights"]], fontsize=8)
            ax.grid(alpha=.18)
            ax.set_xlim(0, horizon)
    axes[0, 0].set_ylim(positions[-1] + 90, -90)
    fig.supxlabel("Simulation time on shared clock (seconds)")
    fig.savefig(OUT/"time-space.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()
