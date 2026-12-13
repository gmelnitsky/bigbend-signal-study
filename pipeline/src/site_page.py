"""Generate the public Big Bend study page from the current run."""
import datetime
import html
import json
import shutil

from common import BUILD, corridor
from report_tables import (ABLATION_HEAD, DIAGNOSTIC_HEAD, RESULT_HEAD, VOLUME_HEAD, ablation_rows,
                           number, result_rows, study_comparison, volume_rows)
from site_figs import map_svg
from site_explain import block

SITE = BUILD / "site"


def table(headers, rows):
    labels = "".join(f"<th>{html.escape(label)}</th>" for label in headers)
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in row) + "</tr>" for row in rows)
    return f'<div class="tw"><table><thead><tr>{labels}</tr></thead><tbody>{body}</tbody></table></div>'


def read(path):
    return json.loads((BUILD / path).read_text(encoding="utf-8"))


def main():
    SITE.mkdir(parents=True, exist_ok=True)
    for source, target in (("report/results.png", "results.png"), ("report/corridor.png", "corridor.png"),
                           ("report/time-space.png", "time-space.png"), ("study1/prediction.png", "study1-prediction.png"),
                           ("study1/convergence.png", "study1-convergence.png"), ("runs/all_runs.csv", "held-out-runs.csv")):
        shutil.copyfile(BUILD / source, SITE / target)
    cor = corridor()
    results = read("results_summary.json")
    validation = read("validation.json")
    study = read("study1/summary.json")
    comparison = read("study1/evaluation.json")
    manifest = read("run_manifest.json")
    demand = read("sumo/demand.json")
    draws = len(comparison["pairs"])
    date = datetime.date.fromisoformat(cor["meta"]["built"][:10])
    day = f"{date:%B} {date.day}, {date.year}"
    current = results["county-current"]["delay_mean"]
    nominal = results["county-nominal"]["delay_mean"] if "county-nominal" in results else None
    formula = results["formula-optimum-standin"]["delay_mean"]
    search = results["study1-sumo-loop"]["delay_mean"]
    summary = study_comparison(comparison)
    comparison_note = " The interval includes zero." if comparison["ci95"] and comparison["ci95"][0] <= 0 <= comparison["ci95"][1] else ""
    nominal_note = f" The nominal-split reconstruction averaged {nominal:.1f} at the same block offsets." if nominal is not None else ""
    small = "<p><b>Smoke run.</b> The short search and small evaluation set check the workflow.</p>" if manifest["study"]["search_budget"] < 120 else ""
    res, diagnostics = result_rows(cor, results)
    prediction, opt, loop = (study[key] for key in ("prediction", "formula_optimizer", "sumo_loop"))
    timing = []
    volumes = []
    provenance = []
    for light in cor["lights"]:
        lid = light["id"]
        name = f"{light['name']} (#{lid})"
        t = light["timing"]
        splits = " ".join(f"{n}:{value}" for n, value in t["splits"].items())
        timing.append([name, t["sheet_date"], t["pattern"], t["C_s"], t["offset_county_s"], splits, t["L_s"],
                       "Adaptive splits documented" if t["adaptive_splits"] else "—"])
        for direction, approach in light["approaches"].items():
            volumes.append([name, direction, approach["q_vph"], *(number(approach["turn_share"][m], ".2f") for m in "LTR"),
                            approach["lanes"], approach["q_ref"].split("/")[-1]])
            provenance.append([name, direction, approach["q_evidence"], approach["lanes_source"], approach.get("s_evidence", approach["s_source"])])
    links = [[f"{link['from']} → {link['to']}", link["length_m"], link["speed_mps"], link["tau_s"]] for link in cor["links"]]
    balancing = [[row["link"], row["direction"], number(row["propagated_vph"], ".0f"), number(row["target_vph"], ".0f"),
                  number(row["balance_vph"], "+.0f"), number(row["platoon_upper"], ".0%")] for row in demand["balancing"]]
    run_rows = [
        [f"Prediction check on {prediction['n_plans']} random feasible plans", number(prediction["spearman"], ".2f"), f"{prediction['sumo_launches']} SUMO launches"],
        ["Variable-cycle formula", f"{opt['objective']:.2f} formula veh-h/h", f"{opt['successful_starts']}/{opt['starts']} converged starts · {opt['seconds']:.2f} s"],
        ["Simulator search", f"{loop['best_training_delay']:.2f} training SUMO veh-h/h",
         f"{loop['evaluations']} objective calls · {loop['infeasible_calls']} infeasible · {loop['sumo_launches']} SUMO launches · {loop['seconds']:.1f} s"],
    ]
    ok = sum(row["geh"] < 5 for row in validation)
    css = """
:root{--bg:#fff;--fg:#000;--mut:#444;--rule:#000;--hair:#bbb;--shade:#f3f3f3;color-scheme:light}
*{box-sizing:border-box}
html{background:var(--bg)}
body{margin:0;background:var(--bg);color:var(--fg);font-family:"Times New Roman",Times,"Liberation Serif",serif;font-size:17px;line-height:1.5;
 padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:40px 64px}
main{max-width:860px;margin:0 auto}
header{text-align:center;border-bottom:2px solid var(--rule);padding-bottom:18px;margin-bottom:22px}
h1{font-size:28px;font-weight:700;line-height:1.2;margin:0 0 8px;text-wrap:balance}
.meta{color:var(--mut);font-size:15px;margin:2px 0}
h2{font-size:20px;margin:34px 0 8px;border-bottom:1px solid var(--rule);padding-bottom:3px}
h3{font-size:17px;margin:20px 0 6px;font-style:italic;font-weight:400}
p,li{max-width:72ch} ol,ul{padding-left:22px}
.abstract{margin:0 auto 10px;max-width:72ch;font-size:16px}
.abstract b{font-variant:small-caps;letter-spacing:.04em}
.tw{overflow-x:auto;margin:8px 0 4px}
table{border-collapse:collapse;width:100%;font-size:14.5px;font-variant-numeric:tabular-nums}
thead th{border-top:1.5px solid var(--rule);border-bottom:1px solid var(--rule);text-align:left;padding:5px 7px;font-weight:700;vertical-align:bottom}
td{border-bottom:1px solid var(--hair);padding:4px 7px;vertical-align:top}
tbody tr:last-child td{border-bottom:1.5px solid var(--rule)}
.cap{font-size:14px;color:var(--mut);margin:2px 0 14px}
figure{margin:14px 0}
figure img,figure svg{display:block;max-width:100%;border:1px solid var(--hair);background:#fff}
figcaption{font-size:14px;color:var(--mut);margin-top:4px}
.figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}
.figs>*{min-width:0}
details{border-top:1px solid var(--hair);margin-top:10px;padding-top:6px}
summary{cursor:pointer;font-weight:700}
details.explain{border:1px solid var(--rule);border-top:1px solid var(--rule);margin:6px 0 12px;padding:0}
details.explain>summary{font-weight:400;font-style:italic;font-size:15px;padding:4px 10px;list-style:none}
details.explain>summary::-webkit-details-marker{display:none}
details.explain>summary::before{content:"▸ "}
details.explain[open]>summary::before{content:"▾ "}
details.explain[open]>summary{border-bottom:1px solid var(--hair)}
.exp{padding:4px 14px 8px;font-size:16px}
.exp p,.exp li{max-width:none}
a{color:var(--fg)}
footer{margin-top:40px;border-top:1px solid var(--rule);padding-top:8px;font-size:13px;color:var(--mut)}
"""

    page = f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Big Bend Signal Timing Study</title><meta name="description" content="Traffic-signal timing on Big Bend Boulevard, CSE 5403">
<style>{css}</style>
<main><header>
<nav><a href="code.html">Simulation + Code →</a></nav>
<h1>Optimizing Traffic-Signal Timing on Big Bend Boulevard</h1>
<p class="meta">CSE 5403 Algorithms for Nonlinear Optimization · Washington University in St. Louis</p>
<p class="meta">Data and simulation workstream · {day}</p>
</header>
{small}
<p class="abstract">In the composite weekday 5–6 p.m. simulation, the County-derived fixed-time baseline averaged <b>{current:.1f}</b> veh-h/h.
The variable-cycle formula plan averaged <b>{formula:.1f}</b> and simulator search averaged <b>{search:.1f}</b> across {draws} paired held-out draws.{nominal_note}</p>
<p>{summary}{comparison_note}</p>
<figure><img src="results.png" alt="Held-out SUMO delay by plan with standard deviation bars">
<figcaption>Delay by plan. Bars show the mean and whiskers show one standard deviation across the same held-out draws.</figcaption></figure>

<h2>1. Corridor and scope</h2>
{block("corridor")}
<figure>{map_svg(cor)}<figcaption>Four Big Bend signals in St. Louis County. Map data © OpenStreetMap contributors.</figcaption></figure>
{table(["link", "length (m)", "speed (m/s)", "free-flow time (s)"], links)}

<h2>2. Data</h2>
<p>County turning counts come from Forsyth (2017), Forest Park Parkway (2021), Wydown (2025), and Clayton (2026).
All transcriptions were checked against the sheets’ printed totals. MoDOT and OpenStreetMap inform the generated lanes and speeds.</p>
<h3>Turning counts and lanes</h3>
{table(["intersection", "approach", "veh/h", "left", "through", "right", "lanes", "source file"], volumes)}
<h3>Documented County timing</h3>
{table(["intersection", "sheet date", "pattern", "cycle (s)", "sheet offset (s)", "phase splits (s)", "derived L (s)", "note"], timing)}
<p>The fixed-time programs use an assumed translation of the County offsets. Forest Park’s weekday PM pattern uses adaptive splits in the field.
The reconstruction includes the five documented right-turn overlaps at Forest Park, Wydown and Clayton.</p>

<h2>3. Method</h2>
{block("model")}
<p>Plans define a cycle, effective Big Bend green, and the start of the Big Bend block on a shared clock. The formula uses directional through-green windows for progression and effective block greens for its Webster terms.
The periodic offset term makes delay nonconvex. The model limits cycle length, green duration and effective saturation, and caps the platoon share at the available upstream through fraction for each link and direction.</p>
{table(["link", "direction", "upstream veh/h", "target veh/h", "balance veh/h", "through share ceiling"], balancing)}
<p>The generated network uses assumed turn-bay lengths and right-turn-on-red permissions. Right-turn access points reconcile counts from different dates.
At Forsyth, the split-phase capacity estimate accounts separately for the dedicated left bay and the through/right lanes. Pedestrians are outside the vehicle simulation.</p>

<h2>4. Stop-line volume fit</h2>
<p>{ok}/{len(validation)} approaches have GEH below five across the County-derived runs. Counts also set entry demand and the interior balancing flows, so this is an in-sample check.</p>
{table(VOLUME_HEAD, volume_rows(validation))}
<p>Independent travel-time and queue measurements would be needed to calibrate field performance.</p>

<h2>5. Results and congestion</h2>
{table(RESULT_HEAD, res)}
<p class="cap">Mean ± standard deviation over {draws} held-out draws. The fixed-cycle formula ablations use the common Webster cycle. Saturated plans are flagged in the formula column.</p>
{table(DIAGNOSTIC_HEAD, diagnostics)}
<p>Delay combines time loss on measured edges and pending-insertion wait over [900, 4500) s. Throughput counts arrivals in the same window.
Measured edges include the active mid-block entrances. Queues longer than a monitored approach lane extend beyond its detector.
Directional through-corridor travel times include the entry wait of vehicles arriving in the window.</p>
<figure><img src="time-space.png" alt="Through-green windows before and after simulator search, northbound and southbound">
<figcaption>Green marks the northbound and southbound through signals recorded from SUMO at one-second steps. Dashed lines illustrate free-flow travel at the posted speeds.</figcaption></figure>

<h2>6. Formula versus simulator search</h2>
{block("study")}
{table(["training test", "result", "compute"], run_rows)}
<p>{summary}{comparison_note} Evaluation uses new route files and SUMO seeds, paired across the two saved plans.</p>
<h3>Which timing changes helped?</h3>
{table(ABLATION_HEAD, ablation_rows(comparison))}
<p>Positive savings mean less SUMO delay for the comparison plan. The first four comparisons hold the cycle fixed.
The final comparison lets the formula retune the cycle, splits and offsets together. Each interval covers one paired comparison.</p>
<div class="figs">
<figure><img src="study1-prediction.png" alt="Formula versus training SUMO delay for random feasible plans"></figure>
<figure><img src="study1-convergence.png" alt="Best training delay by objective call"></figure>
</div>

<h2>7. Reproducing the study</h2>
<p>Download the code and County inputs on the <a href="code.html">Simulation + Code</a> page. Follow the README for macOS, Linux, or Windows.</p>
<p><a href="held-out-runs.csv" download>Download every held-out run, including all 16 stop-line counts (CSV)</a>
 · <a href="run-manifest.json">Run settings, seeds and hashes</a></p>
<details><summary>Appendix · input provenance</summary>{table(["intersection", "approach", "count evidence", "lanes", "capacity basis"], provenance)}</details>
<footer>Generated from the study pipeline on {day}. The browser demo illustrates the timing plans. The tables use SUMO.</footer>
</main></html>
"""
    (SITE / "index.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
