"""Rebuild the SUMO network and evaluate the 11 saved plans on the 10 held-out draws."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SAVED = ROOT / "results"


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        data = list(csv.DictReader(stream))
    runs = {(r["plan"], r["route_seed"], r["sumo_seed"]): r for r in data}
    if not runs or len(runs) != len(data):
        raise ValueError(f"Missing or duplicate runs in {path}")
    return runs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--spot-check", action="store_true",
                        help="Run the County, formula and refined plans on the first held-out draw")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("at least one worker is required")
    out = ROOT / "build" / ("spot-check" if args.spot_check else "replay")
    out.mkdir(parents=True, exist_ok=True)
    expected = rows(SAVED / "held-out-runs.csv")
    plans = list(json.loads((SAVED / "results_summary.json").read_text(encoding="utf-8")))
    draws = json.loads((SAVED / "run_manifest.json").read_text(encoding="utf-8"))["evaluation"]

    if args.spot_check:
        plans = ["county-current", "formula-optimum-standin", "study1-sumo-loop"]
        draws = draws[:1]
        first = str(draws[0]["route_seed"]), str(draws[0]["sumo_seed"])
        keys = [(name, *first) for name in plans]
        expected = {key: expected[key] for key in keys}

    # Isolate generated network files, route draws and bulky per-vehicle logs.
    with TemporaryDirectory(prefix="bigbend-") as tmp:
        work = Path(tmp)
        for folder in ("src", "config"):
            shutil.copytree(ROOT / "pipeline" / folder, work / folder)
        shutil.copytree(SAVED / "plans", work / "plans")
        build = work / "build"
        build.mkdir()
        shutil.copyfile(SAVED / "corridor.json", build / "corridor.json")

        def stage(name, *options):
            subprocess.run([sys.executable, "-X", "utf8", f"src/{name}.py", *options],
                           cwd=work, check=True)

        stage("build_network")
        stage("build_demand", "--eval-draws", str(len(draws)))
        # run_sumo appends the refined plan to the baseline list in a full evaluation.
        baseline = [name for name in plans if name != "study1-sumo-loop"]
        (build / "baseline_plans.json").write_text(json.dumps(baseline), encoding="utf-8")
        stage("run_sumo", "--workers", str(args.workers))
        stage("validate", "county-current")
        for name in ("runs/all_runs.csv", "results_summary.json", "validation.json", "study1/evaluation.json"):
            shutil.copy2(build / name, out)

    actual = rows(out / "all_runs.csv")
    if actual.keys() != expected.keys():
        raise ValueError("The replay produced different plan or seed combinations")
    changed = [k for k in expected if expected[k] != actual[k]]
    print(f"{len(expected) - len(changed)} of {len(expected)} runs match all archived fields.")
    print(f"Replay output: {out}")
    if changed:
        column = "delay_veh_h_per_h"
        diff = max(abs(float(actual[k][column]) - float(expected[k][column])) for k in changed)
        print(f"Maximum absolute delay difference: {diff:.6f} veh-h/h")
        raise SystemExit("Check platform, SUMO version and route generation against results/run_manifest.json.")


if __name__ == "__main__":
    main()
