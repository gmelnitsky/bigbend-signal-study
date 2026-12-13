"""Evaluate saved plans on the same held-out route and driving draws.

All network loss, pending insertion, arrivals and approach detector results
are measured on the same half-open simulation window.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
from tempfile import mkdtemp
import xml.etree.ElementTree as ET

from scipy.stats import t

from common import BUILD, SUMO, corridor, sumo_binary, sumo_environment, tls_links, tls_map
import plan_to_sumo
import plans

RUNS = BUILD / "runs"
ABLATIONS = [
    ("webster-common", "formula-splits-only"),
    ("webster-common", "formula-offsets-only"),
    ("formula-offsets-only", "formula-splits-offsets"),
    ("formula-splits-only", "formula-splits-offsets"),
    ("formula-splits-offsets", "formula-optimum-standin"),
]


def demand():
    return json.loads((SUMO / "demand.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def approaches():
    result = {}
    mapping = tls_map()
    for light in corridor()["lights"]:
        lid = light["id"]
        links = tls_links(mapping[lid]["tls"])
        for direction in light["approaches"]:
            edges = {edge for _, edge, _, label, _ in links if label == direction}
            if not edges:
                raise ValueError(f"No stop-line edge for {lid} {direction}.")
            result[(lid, direction)] = (
                sorted(edge.getID() for edge in edges),
                sorted({lane.getID(): lane.getLength() for edge in edges for lane in edge.getLanes()}.items()),
            )
    return result


def window_counts(path, begin, end):
    """SUMO summary counters include the reported step. The step length is 1 s."""
    before = {"arrived": 0, "teleports": 0} if begin == 0 else None
    after = None
    queue_seconds = steps_in_window = 0
    for row in ET.parse(path).getroot().iter("step"):
        step = float(row.get("time"))
        if step == begin - 1:
            before = row.attrib
        if begin <= step < end:
            queue_seconds += int(row.get("waiting"))
            steps_in_window += 1
        if step == end - 1:
            after = row.attrib
    if before is None or after is None or steps_in_window != end - begin:
        raise ValueError(f"SUMO summary did not cover the whole measurement window: {path}")
    return dict(arrivals=int(after["arrived"]) - int(before["arrived"]), insertion_wait_seconds=queue_seconds,
                running_end=int(after["running"]), waiting_end=int(after["waiting"]),
                teleports=int(after["teleports"]) - int(before["teleports"]))


def stop_line_counts(root):
    left = defaultdict(int)
    for edge in root.iter("edge"):
        left[edge.get("id")] += int(edge.get("left", 0))
    return {f"{lid}:{direction}": sum(left[edge] for edge in edges)
            for (lid, direction), (edges, _) in approaches().items()}


def _measurement_file(out, begin, end, diagnostics):
    root = ET.Element("additional")
    ET.SubElement(root, "edgeData", id="measurement", file="edges.xml", begin=str(begin), end=str(end), excludeEmpty="true")
    if diagnostics:
        lanes = {lane: length for _, items in approaches().values() for lane, length in items}
        for lane, length in sorted(lanes.items()):
            ET.SubElement(root, "laneAreaDetector", id=lane, lane=lane, pos="0", endPos=str(length),
                          period=str(math.gcd(begin, end - begin)), file="approaches.xml", timeThreshold="1", speedThreshold="0.1")
    output = out / "measurement.add.xml"
    ET.ElementTree(root).write(output, encoding="utf-8")
    return output


def _approach_diagnostics(path, begin, end):
    rows = [row for row in ET.parse(path).getroot().iter("interval")
            if begin <= float(row.get("begin")) < float(row.get("end")) <= end]
    if not rows:
        raise ValueError(f"No approach detector intervals within the window: {path}")
    return sum(int(row.get("startedHalts")) for row in rows), max(float(row.get("maxJamLengthInMeters")) for row in rows)


def _travel_times(path, begin, end, starts):
    ids = [light["id"] for light in corridor()["lights"]]
    endpoints = {"NB": (ids[-1], ids[0]), "SB": (ids[0], ids[-1])}
    durations = {d: [] for d in endpoints}
    for row in ET.parse(path).getroot().iter("tripinfo"):
        arrival = float(row.get("arrival"))
        if not begin <= arrival < end or row.get("vaporized"):
            continue
        identifier = row.get("id")
        for direction, (origin, destination) in endpoints.items():
            if identifier.startswith(f"{origin}_{direction}.") and row.get("arrivalLane").startswith(f"{direction}_from_{destination}_"):
                durations[direction].append(arrival - starts[identifier])
    return {d: {"mean_s": statistics.mean(values) if values else None, "trips": len(values)}
            for d, values in durations.items()}


@lru_cache(maxsize=24)
def _scheduled_departures(path):
    return {v.get("id"): float(v.get("depart")) for v in ET.parse(path).getroot().iter("vehicle")}


def run_one(plan_name, scenario, *, program=None, out=None, diagnostics=True):
    dem = demand()
    begin = dem["warmup_s"]
    end = begin + dem["measure_s"]
    hours = dem["measure_s"] / 3600
    if out is None:
        out = RUNS / plan_name / f"route{scenario['route_seed']}"
    out.mkdir(parents=True, exist_ok=True)
    measurement = _measurement_file(out, begin, end, diagnostics)
    program = program if program is not None else SUMO / "plans" / f"{plan_name}.tls.add.xml"
    route_file = SUMO / scenario["routes"]
    cmd = [sumo_binary("sumo"), "-n", str(SUMO / "net.net.xml"), "-r", str(route_file),
           "-a", f"{program},{measurement}", "--seed", str(scenario["sumo_seed"]), "--end", str(end),
           "--step-length", "1", "--summary-output", "summary.xml", "--no-step-log", "--time-to-teleport", "300",
           "--duration-log.disable"]
    if diagnostics:
        cmd += ["--tripinfo-output", "trips.xml"]
    log_path = out / "sumo.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.run(cmd, cwd=out, env=sumo_environment(), stdout=log, stderr=subprocess.STDOUT)
    if process.returncode:
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-3000:]
        raise RuntimeError(f"SUMO failed for {plan_name}, route seed {scenario['route_seed']}:\n{tail}")
    window = window_counts(out / "summary.xml", begin, end)
    edge_data = ET.parse(out / "edges.xml").getroot()
    intervals = edge_data.findall("interval")
    if len(intervals) != 1 or (float(intervals[0].get("begin")), float(intervals[0].get("end"))) != (begin, end):
        raise ValueError(f"Unexpected edge-data measurement interval for {plan_name}, route seed {scenario['route_seed']}.")
    measured = set(dem["measure_edges"])
    edge_loss = sum(float(row.get("timeLoss", 0)) for row in edge_data.iter("edge") if row.get("id") in measured)
    result = dict(plan=plan_name, route_seed=scenario["route_seed"], sumo_seed=scenario["sumo_seed"],
                  delay_veh_h_per_h=(edge_loss + window["insertion_wait_seconds"]) / 3600 / hours,
                  edge_loss_veh_h=edge_loss / 3600, entry_queue_veh_h=window["insertion_wait_seconds"] / 3600,
                  throughput_vph=window["arrivals"] / hours, running_end=window["running_end"],
                  waiting_end=window["waiting_end"], teleports=window["teleports"])
    if diagnostics:
        halts, max_queue = _approach_diagnostics(out / "approaches.xml", begin, end)
        result.update(halts_per_h=halts / hours, max_approach_queue_m=max_queue)
        times = _travel_times(out / "trips.xml", begin, end, _scheduled_departures(route_file))
        for direction, values in times.items():
            result[f"travel_{direction.lower()}_s"] = values["mean_s"]
            result[f"travel_{direction.lower()}_trips"] = values["trips"]
        result["stop_line"] = stop_line_counts(edge_data)
        (out / "metrics.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return result


def summarize(rows):
    delay = [row["delay_veh_h_per_h"] for row in rows]
    summary = {"delay_mean": statistics.mean(delay), "delay_sd": statistics.stdev(delay) if len(delay) > 1 else None,
               "seeds": len(rows), "route_seeds": [row["route_seed"] for row in rows]}
    for name in ("halts_per_h", "throughput_vph", "running_end", "waiting_end", "teleports", "max_approach_queue_m",
                 "travel_nb_s", "travel_sb_s", "travel_nb_trips", "travel_sb_trips"):
        values = [row[name] for row in rows if row[name] is not None]
        summary[f"{name}_mean"] = statistics.mean(values) if values else None
    return summary


def paired_comparison(formula_rows, simulator_rows):
    reference = {(r["route_seed"], r["sumo_seed"]): r["delay_veh_h_per_h"] for r in formula_rows}
    candidate = {(r["route_seed"], r["sumo_seed"]): r["delay_veh_h_per_h"] for r in simulator_rows}
    if not reference or reference.keys() != candidate.keys() or len(reference) != len(formula_rows) or len(candidate) != len(simulator_rows):
        raise ValueError("Paired evaluation requires one run of each plan on each matched evaluation draw.")
    pairs = [{"route_seed": route, "sumo_seed": driving, "formula_delay": ref, "simulator_delay": candidate[(route, driving)],
              "saving": ref - candidate[(route, driving)]} for (route, driving), ref in sorted(reference.items())]
    savings = [pair["saving"] for pair in pairs]
    mean = statistics.mean(savings)
    interval = None
    if len(savings) > 1:
        radius = float(t.ppf(.975, len(savings)-1)) * statistics.stdev(savings) / len(savings)**0.5
        interval = [mean-radius, mean+radius]
    ref_mean = statistics.mean(reference.values())
    return dict(pairs=pairs, mean_saving=mean, pct_saving=100 * mean / ref_mean if ref_mean else None, ci95=interval)


def run_plans(names, scenarios, workers=None, output=BUILD):
    programs = {name: plan_to_sumo.write(plans.load(name), output=output / "sumo/plans" / f"{name}.tls.add.xml")
                for name in names}
    approaches()
    jobs = [(name, scenario) for name in names for scenario in scenarios]
    def score(job):
        name, scenario = job
        folder = output / "runs" / name / f"route{scenario['route_seed']}"
        return run_one(name, scenario, program=programs[name], out=folder)
    with ThreadPoolExecutor(max_workers=workers or min(8, os.cpu_count() or 1)) as executor:
        results = list(executor.map(score, jobs))
    with (output / "runs/all_runs.csv").open("w", encoding="utf-8", newline="") as stream:
        columns = [k for k in results[0] if k != "stop_line"]
        counts = sorted(results[0]["stop_line"])
        writer = csv.DictWriter(stream, fieldnames=columns + ["crossings_" + k for k in counts], lineterminator="\n")
        writer.writeheader()
        for row in results:
            flat = {k: row[k] for k in columns}
            flat.update({"crossings_" + k: row["stop_line"][k] for k in counts})
            writer.writerow(flat)
    by_plan = {name: [row for row in results if row["plan"] == name] for name in names}
    if {"formula-optimum-standin", "study1-sumo-loop"} <= by_plan.keys():
        comparison = paired_comparison(by_plan["formula-optimum-standin"], by_plan["study1-sumo-loop"])
        comparison["ablations"] = []
        for reference, candidate in ABLATIONS:
            if reference in by_plan and candidate in by_plan:
                pair = paired_comparison(by_plan[reference], by_plan[candidate])
                comparison["ablations"].append(dict(reference=reference, candidate=candidate,
                                                    mean_saving=pair["mean_saving"], ci95=pair["ci95"]))
        (output / "study1").mkdir(exist_ok=True)
        (output / "study1/evaluation.json").write_text(json.dumps(comparison, indent=1) + "\n", encoding="utf-8")
    return {name: summarize(rows) for name, rows in by_plan.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plans", nargs="*")
    parser.add_argument("--seeds", type=int, help="use the first N prepared evaluation draws")
    parser.add_argument("--workers", type=int)
    parser.add_argument("--output-dir", type=Path, help="write a standalone evaluation to this directory")
    args = parser.parse_args()
    if args.workers is not None and args.workers < 1:
        parser.error("--workers must be positive")
    scenarios = demand()["evaluation"]
    if args.seeds is not None and not 1 <= args.seeds <= len(scenarios):
        parser.error(f"expected --seeds between 1 and {len(scenarios)} prepared evaluation draws")
    scenarios = scenarios[:args.seeds]
    names = args.plans or [*json.loads((BUILD / "baseline_plans.json").read_text(encoding="utf-8")), "study1-sumo-loop"]
    if len(set(names)) != len(names):
        parser.error("each plan may be selected only once")
    output = BUILD if args.output_dir is None else args.output_dir.resolve()
    if args.plans or args.seeds is not None:
        if args.output_dir is not None and output == BUILD:
            parser.error("choose a separate --output-dir for a subset of the study")
        if args.output_dir is None:
            RUNS.mkdir(parents=True, exist_ok=True)
            output = Path(mkdtemp(prefix="subset-", dir=RUNS))
    summary = run_plans(names, scenarios, args.workers, output)
    (output / "results_summary.json").write_text(json.dumps(summary, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Evaluation written to {output}")
    for name, row in sorted(summary.items(), key=lambda item: item[1]["delay_mean"]):
        spread = f" ± {row['delay_sd']:.2f}" if row["delay_sd"] is not None else ""
        print(f"{name:26s} {row['delay_mean']:7.2f}{spread} veh-h/h, "
              f"{row['throughput_vph_mean']:.0f} arrivals/h on {row['seeds']} matched draws")


if __name__ == "__main__":
    main()
