"""Audit the archived ten-draw evaluation and recompute Table 1 and Figure 1.

Requires only the Python 3.12 standard library. All paths are relative to this file.
"""
import csv
import hashlib
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import correlation, mean, stdev

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results"
FORMULA = "formula-optimum-standin"
REFINED = "study1-sumo-loop"
TABLE = {
    "county-current": "County timing estimate",
    "webster-common": "Shared Webster plan",
    "formula-splits-only": "Splits only",
    "formula-offsets-only": "Offsets only",
    "formula-splits-offsets": "Splits and offsets",
    FORMULA: "Variable-cycle formula",
    REFINED: "SUMO refinement",
}
PAIRS = (
    ("Offsets only", "Shared Webster plan", "webster-common", "formula-offsets-only"),
    ("Splits only", "Shared Webster plan", "webster-common", "formula-splits-only"),
    ("Splits and offsets", "Offsets only", "formula-offsets-only", "formula-splits-offsets"),
    ("Variable-cycle formula", "Splits and offsets at 150 s", "formula-splits-offsets", FORMULA),
    ("SUMO refinement", "Variable-cycle formula", FORMULA, REFINED),
)
# The archived experiment has ten pairs. The two-sided 95% t critical value has 9 df.
T975_DF9 = 2.2621571628540993


def read_json(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def read_csv(name):
    with (DATA / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def equal(value, expected, label):
    check(isclose(value, expected, rel_tol=1e-10, abs_tol=1e-10),
          f"{label} differs: calculated {value}, recorded {expected}")


def verify_files(manifest):
    for old, new in (("build/runs/all_runs.csv", "held-out-runs.csv"),
                     ("build/results_summary.json", "results_summary.json"),
                     ("build/study1/evaluation.json", "search/evaluation.json")):
        verify_hash(DATA / new, manifest["outputs_sha256"][old])
    for plan, digest in manifest["plans_sha256"].items():
        verify_hash(DATA / plan, digest)
    for name, digest in manifest["inputs_sha256"].items():
        # The timing parser regenerates this intermediate from the four archived PDFs.
        if name != "data/measured/county_timing.json":
            verify_hash(ROOT / "pipeline" / name, digest)


def verify_hash(path, digest):
    data = path.read_bytes()
    if path.suffix != ".pdf":
        data = data.replace(b"\r\n", b"\n")
    check(hashlib.sha256(data).hexdigest() == digest, f"SHA-256 mismatch for {path}")


def delays_by_plan():
    manifest = read_json("run_manifest.json")
    verify_files(manifest)
    summary = read_json("results_summary.json")
    draws = {(r["route_seed"], r["sumo_seed"]) for r in manifest["evaluation"]}
    check(len(draws) == len(manifest["evaluation"]) == 10 and len(summary) == 11,
          "Expected ten distinct paired scenarios for each of eleven plans")
    delays = {name: {} for name in summary}
    observations = {name: [] for name in summary}
    for row in read_csv("held-out-runs.csv"):
        name = row["plan"]
        key = int(row["route_seed"]), int(row["sumo_seed"])
        check(key in draws and key not in delays[name], f"Unexpected or duplicate pair {name} {key}")
        delay = float(row["delay_veh_h_per_h"])
        equal(delay, float(row["edge_loss_veh_h"]) + float(row["entry_queue_veh_h"]), name)
        delays[name][key] = delay
        observations[name].append(row)
    for name, runs in delays.items():
        check(runs.keys() == draws, f"Incomplete cohort for {name}")
        equal(mean(runs.values()), summary[name]["delay_mean"], name)
        equal(stdev(runs.values()), summary[name]["delay_sd"], name)
        for direction in ("nb", "sb"):
            field = f"travel_{direction}_s"
            equal(mean(float(r[field]) for r in observations[name]), summary[name][field + "_mean"], name)
    return delays, observations


def contrasts(delays):
    evaluation = read_json("search/evaluation.json")
    archived = {(r["reference"], r["candidate"]): r for r in evaluation["ablations"]}
    archived[FORMULA, REFINED] = evaluation
    for label, reference, base, candidate in PAIRS:
        diff = [v - delays[candidate][key] for key, v in delays[base].items()]
        center = mean(diff)
        radius = T975_DF9 * stdev(diff) / sqrt(len(diff))
        low, high = center - radius, center + radius
        saved = archived[base, candidate]
        equal(center, saved["mean_saving"], label)
        equal(low, saved["ci95"][0], label)
        equal(high, saved["ci95"][1], label)
        yield label, reference, center, low, high, sum(d > 0 for d in diff)


def main():
    delays, observations = delays_by_plan()
    print("Verified 110 archived runs across 11 plans and 10 seed pairs.")
    print("\nTable 1   SUMO delay (vehicle-hours in the peak hour)")
    print(f"{'Plan':<26} {'Cycle (s)':>10} {'Mean':>9} {'SD':>8} {'NB (s)':>9} {'SB (s)':>9}")
    for name, label in TABLE.items():
        cycle = read_json(f"plans/{name}.json")["C"]
        vals = delays[name].values()
        nb, sb = [mean(float(r[field]) for r in observations[name])
                  for field in ("travel_nb_s", "travel_sb_s")]
        print(f"{label:<26} {cycle:10.1f} {mean(vals):9.1f} {stdev(vals):8.1f} {nb:9.1f} {sb:9.1f}")
    pct = 100 * (1 - mean(delays[FORMULA].values()) / mean(delays["county-current"].values()))
    print(f"Formula plan vs County-derived plan: {pct:.1f}% less simulated delay.")
    for field in ("edge_loss_veh_h", "entry_queue_veh_h", "travel_nb_s", "travel_sb_s"):
        diff = (mean(float(r[field]) for r in observations["county-current"])
                - mean(float(r[field]) for r in observations[FORMULA]))
        print(f"  Reduction in {field}: {diff:.1f}")
    print("\nFigure 1   Paired savings (positive favors first plan)")
    for name, ref, m, low, high, wins in contrasts(delays):
        print(f"{name} vs {ref}: {m:+.2f} [{low:+.2f}, {high:+.2f}], lower delay on {wins}/10 draws")
    prediction = read_csv("search/prediction.csv")
    stats = read_json("search/summary.json")
    check(len(prediction) == stats["prediction"]["n_plans"], "Missing prediction sample")
    rho = correlation([float(r["formula_delay"]) for r in prediction],
                      [float(r["sumo_delay"]) for r in prediction], method="ranked")
    equal(rho, stats["prediction"]["spearman"], "Rank correlation")
    history = read_csv("search/optimization.csv")
    search = stats["sumo_loop"]
    check(len(history) == search["evaluations"] and
          sum(int(r["launches"]) for r in history) == search["sumo_launches"], "Search log differs")
    print(f"\nSpearman correlation on {len(prediction)} training plans: {rho:.3f}")
    print(f"Simulator search: {len(history)} calls, {search['sumo_launches']} SUMO launches.")


if __name__ == "__main__":
    main()
