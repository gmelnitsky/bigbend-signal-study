# Signal timing on Big Bend Boulevard

**CSE 5403 · Algorithms for Nonlinear Optimization · Washington University in St. Louis**

Noah Benschine, Diego Gonzalez, Ross Goldberg, Gabriel Melnitsky and Michael Xu

[Explore the Big Bend study](https://bigbend-signal-study.pages.dev/) · [View the corridor](results/corridor.png) · [Inspect the 110 SUMO runs](results/held-out-runs.csv) · [Read the simulation methods](pipeline/README.md)

We studied four signals along Big Bend from Forest Park Parkway through Forsyth and Wydown to Clayton Road. How much delay can we save during the evening peak hour by changing when each light turns green, how long it stays green and how often the cycle repeats?

## What changed in the simulation

Across ten paired traffic scenarios, the County timing estimate averaged **247.0 vehicle-hours of delay** during the peak hour. Our variable-cycle plan averaged **146.5**, a **40.7% reduction**. Of the 100.5 vehicle-hours saved, 81.9 came from less time lost on the road and 18.6 from shorter waits to enter.

With Webster’s splits and a 150-second cycle, adjusting only the offsets reduced delay in all ten scenarios. Giving the optimizer control of the cycle as well as the splits and offsets brought the cycle down to 125.5 seconds. Further search in SUMO saved another 1.54 vehicle-hours on average, but the paired 95% confidence interval included zero.

![Figure 1. Mean paired delay savings and 95% confidence intervals for five plan comparisons. Offsets alone saved 31.94 vehicle-hours per hour compared with shared Webster timing.](results/paired-delay.png)

**Scope.** We combined weekday 5–6 p.m. counts collected in different years. The County plan approximates field operation with fixed timing. The [volume check](results/validation.md) uses counts that also informed demand. Independent observations would be needed to estimate savings in the field. The browser simulation illustrates the signals. Table 1 and Figure 1 use the SUMO runs.

## Verify the report

From the repository root, run this with Python 3.12. It uses only the standard library and leaves the archived files unchanged.

```sh
python scripts/check_results.py
```

The check verifies the archived input, plan and output hashes available here. It pairs runs by both route seed and SUMO seed, then recomputes the seven rows of Table 1, the five intervals in Figure 1 and the rank correlation for 30 training plans.

The [run manifest](results/run_manifest.json) records the code and input hashes from the [original SUMO run revision](https://github.com/gmelnitsky/bigbend-signal-study/tree/61d0dd21e259b229e0fab8719b588d455bd0ed97). Some paths and packaging code changed for this submission. The replay command uses the saved plans and seeds to check the archived results with the packaged simulator code.

| Report material | Source and evidence |
| --- | --- |
| Turning counts, signal timing and assumptions | [County files](pipeline/data/measured/), [network and traffic data](pipeline/data/raw/), [settings](pipeline/config/) |
| Two-phase MAXBAND and nonlinear comparison | [Historical and updated comparisons](models/README.md), [historical inputs](results/optimizer_input_v3.json), [historical rerun](results/historical_comparison.json), [v4 archive](results/comparison.json) |
| SLSQP restarts, saturation sensitivity and convexity | [Historical model audit](models/README.md#restart-sensitivity-and-convexity-checks), [audit results](results/report_diagnostics.json) |
| Revised delay formula and SUMO evaluation | [Formula](pipeline/src/formula.py), [signal plans](results/plans/), [simulation code](pipeline/src/run_sumo.py) |
| Table 1 and Figure 1 | [Plan means](results/results_summary.json), [paired differences](results/search/evaluation.json), [figure script](scripts/plot_results.py) |
| Computational cost and search quality | [Prediction sample](results/search/prediction.csv), [search history](results/search/optimization.csv), [timings](results/search/summary.json) |
| Software, seeds and checksums | [Original run manifest](results/run_manifest.json), [pinned packages](pipeline/requirements.txt) |

The [historical two-phase comparison](models/README.md) reruns the archived v3 inputs and estimates 142.93 with zero offsets, 126.42 with MAXBAND, and 114.23 with SLSQP, in vehicle-hours of delay per hour. The model notes explain the later Forsyth capacity correction and the small difference from the report's MAXBAND estimate. The revised formula used for the optimized plans in Table 1 accounts for directional through greens and limits platoons by available upstream traffic.

## Run the code

Use Python 3.12 in a virtual environment. The pinned packages include SUMO 1.28.0. Install Node.js 22 or later for the website and JavaScript tests.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r pipeline/requirements.txt
```

**macOS or Linux**

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r pipeline/requirements.txt
```

Run any of these commands from the root with the environment active.

| Goal | Command |
| --- | --- |
| Redraw Figure 1 | `python scripts/plot_results.py` |
| Rerun the historical zero-offset, MAXBAND and SLSQP comparison | `python models/compare_models.py --historical --output build/historical-comparison.json` |
| Check restarts, saturation limits and convexity | `python models/audit_report.py --output build/report-diagnostics.json` |
| Replay the three main plans on one scenario | `python scripts/replay.py --spot-check` |
| Replay all 11 archived plans on ten scenarios | `python scripts/replay.py --workers 4` |
| Check the complete workflow with a shorter search and two evaluation draws | `python -X utf8 pipeline/run_all.py --smoke` |
| Rebuild the inputs, optimize from scratch, run SUMO and generate the website | `python -X utf8 pipeline/run_all.py --workers 4` |

The replay rebuilds the network and demand using the saved corridor and plans. It compares each simulated row with the archive. A full rebuild also repeats the optimization, so solutions and runtimes may vary. The short run checks the workflow and uses a smaller sample than the report.

New results go to `build/` or `pipeline/build/`. New plans go to `pipeline/plans/`. The [archive](results/) stays separate. See the [pipeline guide](pipeline/README.md) for the measurement window, seed assignments, local website and output files.

### Submission archive

From a Git checkout, package the checked-out revision with:

```sh
git -c core.autocrlf=false archive --format=zip --prefix=Big_Bend_Submission/ --output=../Big_Bend_Submission.zip HEAD
```

The archive includes the models, pipeline, original inputs, tests and saved results. Git's export rule leaves the team report drafts out of the software package. The website download covers the SUMO pipeline. The repository archive contains the two-phase models and their evidence as well.

### Tests

```sh
python -m unittest discover -s models
python -X utf8 -m unittest discover -s pipeline/tests
node --test pipeline/tests/mini.test.js
```

### Sources

The [Big Bend pipeline](https://github.com/gmelnitsky/bigbend-signal-study/tree/351bf93f18d23ab7351eeed7358f83cf37f84afe) and [Noah Benschine’s comparison code](https://github.com/NoahBenschine/5403_traffic_project/tree/f9219c86f1490c420e5ba6d7a05a11636d1d121f) are included here. The data come from St. Louis County, MoDOT and [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The [source appendix](pipeline/src/code_page.py) lists the original data links.
