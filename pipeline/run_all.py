"""Rebuild Big Bend from source inputs using an environment with requirements.txt installed."""
import argparse
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parent
TEXT_EXTENSIONS = {".py", ".js", ".sh", ".txt", ".toml", ".json", ".xml", ".csv", ".osm"}


def content_hash(path):
    data = path.read_bytes()
    if path.suffix in TEXT_EXTENSIONS:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def preflight():
    config = tomllib.loads((ROOT / "config/corridor.toml").read_text(encoding="utf-8"))
    timing = ROOT / "data/measured/county-timing"
    missing = [lid for lid in config["corridor"]["order"] if len(list(timing.glob(f"{lid}-*.pdf"))) != 1]
    if missing:
        raise ValueError(f"Expected one County PDF for each of these lights under {timing.relative_to(ROOT)}: {', '.join(missing)}")
    if shutil.which("node") is None:
        raise ValueError("Node.js is required to generate the browser demo and code pages.")
    return config


def stage(label, command):
    print(f"\n== {label}", flush=True)
    env = os.environ.copy()
    env.setdefault("MPLCONFIGDIR", str(ROOT / "build/runs/matplotlib"))
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def python_stage(label, name, *args):
    stage(label, [sys.executable, "-X", "utf8", "-B", f"src/{name}.py", *map(str, args)])


def write_manifest(draws, starts, random_plans, budget):
    inputs = sorted(path for folder in ("config", "data/raw", "data/measured") for path in (ROOT / folder).rglob("*")
                    if path.is_file() and path.suffix not in {".txt"})
    code = [ROOT / "run_all.py", ROOT / "run_all.sh", ROOT / "requirements.txt",
            *sorted((ROOT / "src").glob("*.py")), *sorted((ROOT / "sim").glob("*.js"))]
    def hashes(files):
        return {path.relative_to(ROOT).as_posix(): content_hash(path) for path in files}

    build = ROOT / "build"
    result = json.loads((build / "results_summary.json").read_text(encoding="utf-8"))
    demand = json.loads((build / "sumo/demand.json").read_text(encoding="utf-8"))
    plans = [ROOT / "plans" / f"{name}.json" for name in result]
    manifest = dict(python=sys.version.split()[0], platform=sys.platform,
                    hash_convention="SHA-256 with CRLF normalized to LF for text; PDFs use original bytes. Route draw hashes use the exact generated route XML.",
                    node=subprocess.check_output(["node", "--version"], text=True).strip(),
                    packages={name: version(name) for name in ("eclipse-sumo", "sumo-data", "pymupdf", "numpy", "scipy", "matplotlib")},
                    window_s=[demand["warmup_s"], demand["warmup_s"] + demand["measure_s"]],
                    study=dict(evaluation_draws=draws, formula_starts=starts, prediction_plans=random_plans, search_budget=budget),
                    training=demand["training"], evaluation=demand["evaluation"][:draws],
                    inputs_sha256=hashes(inputs), code_sha256=hashes(code), plans_sha256=hashes(plans),
                    outputs_sha256=hashes([build / "sumo/net.net.xml", build / "runs/all_runs.csv",
                                           build / "study1/evaluation.json", build / "results_summary.json",
                                           *(build / "sumo/plans" / f"{name}.tls.add.xml" for name in result)]))
    text = json.dumps(manifest, indent=1) + "\n"
    (build / "run_manifest.json").write_text(text, encoding="utf-8")
    site = build / "site"
    site.mkdir(exist_ok=True)
    (site / "run-manifest.json").write_text(text, encoding="utf-8")


def build_site():
    python_stage("Report tables and figures", "report_tables")
    python_stage("Local review page", "review_page")
    python_stage("Browser demo data", "sim_export")
    stage("Browser demo check", ["node", "sim/validate.js", "5"])
    python_stage("Main site page", "site_page")
    python_stage("Source appendix and submission ZIP", "code_page")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draws", type=int, nargs="?", help="held-out draw count (default 10)")
    parser.add_argument("--smoke", action="store_true", help="short end-to-end check with two held-out draws")
    parser.add_argument("--workers", type=int, help="parallel SUMO workers for final scoring")
    args = parser.parse_args()
    draws = args.draws if args.draws is not None else (2 if args.smoke else 10)
    if draws < 1 or (args.workers is not None and args.workers < 1):
        parser.error("draws and workers must be positive")
    try:
        config = preflight()
    except ValueError as err:
        parser.error(str(err))
    starts, random_plans, budget = (3, 3, 12) if args.smoke else (30, 30, 120)

    python_stage("Parse County counts", "parse_county_counts")
    python_stage("Parse County timing", "parse_county_timing")
    python_stage("Verify printed count totals", "verify_counts")
    python_stage("Build corridor inputs", "derive")
    data = json.loads((ROOT / "build/corridor.json").read_text(encoding="utf-8"))
    design = config.get("timing", {}).get("pattern", "37")
    for light in data["lights"]:
        timing = light.get("timing")
        if not timing or timing["pattern"] != design:
            raise ValueError(f"{light['id']}: County timing for design pattern {design} is missing.")
        if any(a["q_source"] != "measured" for a in light["approaches"].values()):
            raise ValueError(f"{light['id']}: measured design-hour turning counts are incomplete.")
    python_stage("Export optimizer data", "to_optimizer")
    python_stage("Build SUMO network", "build_network")
    python_stage("Generate training and held-out route draws", "build_demand", "--eval-draws", draws)
    python_stage("Build baselines and formula plans", "plans", "--starts", starts)
    python_stage("Run prediction tests and simulator search", "study1", "--n-random", random_plans, "--budget", budget)
    worker_args = ("--workers", args.workers) if args.workers is not None else ()
    python_stage("Score every saved plan on held-out draws", "run_sumo", *worker_args)
    python_stage("Check stop-line volumes", "validate", "county-current")
    write_manifest(draws, starts, random_plans, budget)
    build_site()
    print("\nOpen REVIEW.html or serve build/site locally.")


if __name__ == "__main__":
    main()
