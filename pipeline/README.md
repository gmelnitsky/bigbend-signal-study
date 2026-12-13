# Big Bend corridor data and simulation pipeline

CSE 5403 traffic-signal project. Four Big Bend signals run north to south from Forest Park Parkway (#051) through Forsyth (#040) and Wydown (#063) to Clayton Road (#034). The evaluation models a composite weekday 5–6 p.m. scenario assembled from four County count dates.

## Reproduce the results

Use Python 3.12 and Node.js 22 or later. The pinned Python requirements install SUMO 1.28.0 as well as its tools. The data directory includes all four County PDFs and the hand-transcribed count CSVs.

On macOS or Linux, from the pipeline directory.

```sh
bash run_all.sh
bash run_all.sh --smoke
```

On Windows PowerShell, from the pipeline directory.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 run_all.py
```

The full run uses 30 formula starts, 30 formula-prediction samples, a 120-call simulator-search budget, and 10 paired held-out runs per plan. It can take tens of minutes. Use `--smoke` to check the entire workflow with a shorter search and two held-out draws. Use `--workers N` to limit concurrent scoring processes. A positional integer sets the held-out draw count.

The command verifies the original inputs, builds the corridor and SUMO network, generates route draws, creates the baseline and formula plans, runs the prediction test and simulator search, scores every saved plan on held-out draws, checks volumes, and regenerates the review page, report, site, and ZIP. It stops at the failing stage. The paired results are in `build/study1/evaluation.json`. See `build/run_manifest.json` for the run settings, hashes, and seed assignments, and `build/runs/` for per-draw metrics and SUMO logs.

Use `build/site/held-out-runs.csv` to audit the reported statistics without running SUMO. Each row gives both seeds, the two delay components, arrivals, congestion measures and all 16 stop-line counts for one plan. The CSV is a copy of `build/runs/all_runs.csv`. For a spot check after the full run, `python -X utf8 src/run_sumo.py county-current --seeds 1` writes to a separate directory under `build/runs/`. Use `--output-dir PATH` to choose its location.

Open `REVIEW.html` for the local report preview. To preview the site and demo, run `python -m http.server --directory build/site` and open `http://localhost:8000`.

Run the regression checks from the pipeline directory with the project environment active.

```sh
python -X utf8 -m unittest discover -s tests
node --test tests/mini.test.js
```

## Data and model

- The 5–6 p.m. demand is assembled from the Forsyth 2017, Forest Park 2021, Wydown 2025, and Clayton 2026 turning counts. All four transcriptions are checked against printed totals. MoDOT and OpenStreetMap inform the generated network. Bay lengths, saturation flows, right-turn permissions, and mid-block balancing remain modeling assumptions. Pedestrians are outside this vehicle simulation.
- `county-current` is a County-derived fixed-time approximation with demand-adjusted protected-left green. `county-nominal` uses the nominal County phase splits with the same encoded block offsets. Those offsets use an assumed translation from the written timing sheets. Forest Park's Pattern 37 uses adaptive splits in the field.
- The phase parser reads the coordinated phases from each pattern table and preserves the right-turn overlaps printed on continuation lines at Forest Park, Wydown and Clayton. At Forsyth, the two cross-street phases serve one direction at a time. Each phase's effective capacity uses the more heavily loaded of its dedicated left bay and its through/right lanes.
- Each plan specifies a cycle in seconds, effective Big Bend green `g_main`, and `offset_s` at the start of the Big Bend block on the shared clock. The directional through greens can start later. The formula uses the same ring schedule as SUMO for progression. Its Webster terms use effective block green and block-level saturation estimates. The optimizer JSON exports per-light clearance-based lost time, vehicle minima, turn shares, saturation parameters and directional platoon bounds. Use `plans.check(plan, cor, optimizer_candidate=True)` to check a candidate against the study constraints.
- The real counts inform both the input rates and the interior balancing flows. `build/report/validation.md` is an in-sample volume-fit check with actual stop-line crossings. Independent travel times and queues would be needed to calibrate corridor performance in the field.

## Optimization and metrics

The variable-cycle plan uses multistart SLSQP on the formula. The simulator search uses Nelder–Mead from that plan with two fixed training scenarios. The saved plans are evaluated on separate route draws and separate SUMO driving seeds, paired across plans. Positive paired savings favor the simulator-search plan. The comparison reports a paired t interval across the draws.

The corrected network models right turns into and out of three mid-block access points. Netconvert's turn directions are checked at all 12 connections. Training uses route seeds 42–43 and driving seeds 1–2. The ten held-out scenarios for this network use route seeds 2042–2051 and driving seeds 2001–2010. The report also gives paired differences for the fixed-cycle comparisons.

The fixed-cycle ablations share the common Webster cycle. Splits-only fixes the offsets at zero, offsets-only fixes Webster splits, and splits-plus-offsets varies both. The full formula plan can also change the cycle. County and other reference plans outside the Webster range keep their SUMO results and show a formula status in the table.

The window is `[900, 4500)` seconds. Delay is time loss on the corridor and its entry approaches, including active mid-block entrance lanes, plus the integral of the pending-insertion queue. Junction-internal lanes and sink edges are outside this delay measure. Throughput is actual arrivals in the window. Approach halts are detector events below 0.1 m/s for one second. The maximum queue is measured within a single monitored stop-line lane. A queue extending farther upstream is truncated at the detector boundary. Directional end-to-end travel times use in-window arrivals on through-corridor routes and include insertion wait. Remaining vehicles and teleports are reported separately.

The browser mini-simulator is an illustration. Its saved presets use the exported signal states, and its traffic engine and demand draws are simplified. Use the SUMO results for comparisons.
