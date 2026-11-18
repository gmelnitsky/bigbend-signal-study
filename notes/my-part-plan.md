# Gabriel + Diego: full plan for our part (PLANNING, nothing built yet)

Written 2026-11-17 from: `src/Project.txt` (assignment), `team/plan.html` (team plan), `notes/meeting-prep-2026-11-10.txt`
(Michael's model), `notes/option-b-data-plan.md` (data gaps + placeholders), `data/forsyth-bigbend/` (data pulled).
No dates on purpose (Gabriel: order of work only).

---

## 0. DECISIONS (2026-11-17)

| Item | Decision | Who / why |
|---|---|---|
| Lights | **Big Bend: Forest Park Pkwy (051) → Forsyth (040) → Wydown (063) → Clayton Rd (034)** | Gabriel: "the lights we have most data on". FPP + Clayton Rd have County counts on all 4 legs; Forsyth both Big Bend legs; Wydown one leg; Kingsbury has none. Spacing 469 / 459 / 958 m |
| Peak | **PM** | Gabriel |
| Code location | **here: `project/pipeline/`**; sharing later | Gabriel |
| Left-turn arrows | **Future work.** Model stays 2-phase (Michael+Noah's formulation); SUMO keeps real turn movements with permissive lefts; stated as a simplification. If the field session sees protected arrows, record them | Claude's judgment (Gabriel delegated); flag to group |
| Objective | **Delay only** (as in the model). SUMO reports stops + throughput as extra metrics | Claude's judgment (Gabriel delegated) |
| Study 1 | As in section 5F (formula-optimized vs SUMO-in-the-loop optimized, both judged in SUMO) | Plan; group to confirm |

## 1. What the assignment requires (quoted from Project.pdf)

- Deliverables: "a detailed 8-12 page written technical report (letter-size, single space)" and "the software package you have
  implemented. Include a README file with clear instructions on how to duplicate the results in the report. Email the package to the
  TA (cai.d@wustl.edu) cc all group members." Report: "Submit the entire report in a single PDF file via Canvas".
- Applications track, required: "a) formulate a well-defined application problem, b) survey existing optimization models for this
  application and discuss their pros and cons, c) develop an optimization model for the application, d) use an existing solver to
  obtain the solution, and e) verify the solution quality using application data."
- Plus one or more of: "Compare different models for the problem, in terms of optimization difficulty, computational cost, and solution
  quality." / "Modify and customize an exiting optimization package ..." / "Incorporate domain-knowledge to improve the optimization
  speed and quality."
- "You must also clearly state the partition of work and the contributions of each team member." ... "Failure to do so may lower the
  scores of all team members."
- "Do not submit lengthy computer program outputs."
- Grading: "a) Project idea and contributions ... b) Technical strength, including: technical soundness, correctness of the approach,
  implementation efforts. c) Presentation quality ... analysis of experimental results, and insights."

**Where our part lands:** (e) "verify the solution quality using application data" is literally our job (real corridor data + SUMO).
Study 1 (simulator-in-the-loop vs formula model) is a "Compare different models" study. The README/rerun package is ours.

## 2. Our role (team plan)

Gavi + Diego: "Data (counts, distances, lanes, current timing from City) · SUMO network + pipeline · Study 1 (simulator vs. formula) ·
Data/Setup sections · assemble report, code package + README, submit". No talk.
Hand-offs we owe: corridor data + SUMO network → Michael+Noah; current-timing plan; SUMO results for every plan; Study 1 results;
rehearsal question list; assembled draft; final submission. Hand-offs we receive: data template + plan-file format (Michael+Noah,
never arrived), optimized plans, report sections + Contributions lines.
Team rules: one shared repo/folder; post "sent: <file>" in chat per hand-off.

## 3. The model we feed (Michael, Nov 10)

Two-phase lights (main road green, then side street green), shared cycle C, main green g_i (side gets C − L − g_i), offsets ω_i
(fraction of C, ω_1 = 0). Delay = Webster (side streets + corridor ends) + platoon delay (main road between lights, uses τ_i and p).
Constraints: Cmin ≤ C ≤ Cmax, min greens, x ≤ xmax (0.9).
**Inputs it needs:** N lights; τ_i between lights (distance ÷ speed, each direction); q_ia veh/h for a ∈ {main both dirs, side both
dirs} at every light; s_ia (≈1800 veh/h/lane × lanes); L; p; g_min; Cmin/Cmax; xmax.
On Big Bend: **main road = Big Bend (NB/SB)**, side = the cross street (EB/WB).
Note: the model has no left-turn phases; real lights may. Team plan lists "left-turn arrows now or future work?" as undecided.

## 4. Architecture (built for easy change)

Principle: **one canonical corridor dataset + one canonical plan format; everything else is an adapter.** If Michael+Noah's format
changes, or a number gets replaced by a measured one, exactly one file changes and everything downstream regenerates.

```
project/pipeline/
  config/
    corridor.toml        # WHICH lights, peak hour, global params (L, p, gmin, Cmin, Cmax, xmax, sat flow/lane, speeds)
    assumptions.toml     # every assumed/derived factor in one place (peak-hour factor, dir split, turn shares) + its evidence
  data/
    raw/                 # untouched pulls: County signals/counts, MoDOT AADT, OSM extract (read-only, with README)
    measured/            # field-session sheets, County/Clayton replies when they arrive (empty for now)
  build/                 # GENERATED, never hand-edited; deleted + rebuilt by `make`
    corridor.json        # canonical dataset: per light, per approach: q, lanes, s, + "source" (measured/derived/assumed) + note
    optimizer_input.*    # adapter output in Michael+Noah's format
    sumo/                # net.xml, routes, tls programs, sumocfg
    runs/                # per plan × seed metrics
  src/
    derive.py            # raw + measured + assumptions → corridor.json  (measured always overrides derived/assumed)
    to_optimizer.py      # corridor.json → optimizer format  (THE ONLY FILE that knows their format)
    build_network.py     # OSM extract → SUMO net (netconvert), trimmed to the chosen lights
    build_demand.py      # corridor.json → SUMO flows/routes (turn shares from corridor.json)
    plans.py             # canonical plan format (JSON: C, per light g + offset, source) + baseline generators
                         #   (equal split, Webster per light, current/estimated) + reader for their plan files
    plan_to_sumo.py      # plan JSON → SUMO tlLogic programs
    run_sumo.py          # every plan × N seeds → delay, stops, throughput → CSV
    validate.py          # SUMO volumes vs County peak counts (sanity check)
    study1.py            # simulator-in-the-loop vs formula model
    report_tables.py     # provenance table, data tables, result tables/figures for the report
  Makefile / run_all.sh  # one command rebuilds everything from config + data (this IS the README rerun)
  README.md
```

Mutability rules:
- Change a light set / peak hour / parameter → edit `config/corridor.toml`, rerun.
- Replace an estimate with a measurement → drop the file in `data/measured/`, rerun; `derive.py` prefers measured and the
  provenance tag flips automatically.
- Their format changes → edit `to_optimizer.py` / the plan reader in `plans.py` only.
- Every generated file carries a version stamp (dataset version + which inputs were measured vs assumed).
- Plain Python + CSV/JSON/TOML (TOML readable with the built-in `tomllib`): no exotic dependencies. SUMO from `pip install
  eclipse-sumo` (gives sumo, netconvert, sumolib, traci; not installed yet).
- Lives in the team's shared repo/folder once we know where it is.

## 5. Work in order

**A. Decide (with group)**
1. Tell group: Option B (Big Bend by Forsyth) + evidence-based estimates, tagged and transparent. Get OK.
2. ~~Which 4 lights~~ DECIDED: FPP → Forsyth → Wydown → Clayton Rd (tell group).
3. ~~Peak hour~~ DECIDED: PM.
4. Michael+Noah: data template + plan format, or `signal_opt.py` so we match its inputs. If none: we propose ours (corridor.json /
   plan JSON above) and they adapt once.
5. Shared repo: later; code lives in `project/pipeline/` for now.
6. Left arrows = future work; objective = delay only (Claude, delegated). Group to confirm these + Study 1 (see F, 8.5).

**B. Ask (background)**
7. County email (timing sheets 051/040/063/034). 8. Clayton email (Big Bend Overlay conceptual traffic analysis).

**C. Build v1 (estimates)**
9. Set up `pipeline/` skeleton, config files, install SUMO.
10. `derive.py` → `corridor.json` v1 with provenance tags (County counts + derived/assumed per option-b-data-plan.md).
11. `to_optimizer.py` (their format, or ours).
12. `build_network.py` from the OSM extract already on disk; clean lanes/turn bays against street view.
13. `build_demand.py`; `validate.py` sanity check vs County counts.
14. `plans.py` baselines: equal split, Webster per light, estimated-current; `plan_to_sumo.py`; one smoke-test run.
15. Hand v1 to Michael+Noah ("sent: corridor v1").

**D. Measure**
16. Field session: one rush hour, one person per light. Counting sheet: cars per approach per movement (L/T/R) in 15-min blocks;
    stopwatch green/yellow/red per direction over several cycles; clock time each main-road green starts (synced phones → offsets).
    Minimum fallback: 15 min at one light for the cycle length.
17. Enter into `data/measured/`, rerun → v2. Same for any County/Clayton reply.

**E. Run**
18. Read their optimized plans; run every plan (current, equal split, Webster, SUMO built-in tools, theirs) × several seeds.
19. Results CSV + figures → Michael+Noah.

**F. Study 1 (simulator-in-the-loop vs formula model)**
20. Define with group. Working version: optimize the same knobs (C, g, offsets) two ways: (i) their formula model; (ii) a black-box
    optimizer whose objective is SUMO's measured delay. Compare solution quality (both judged in SUMO), compute cost, and how well
    the formula predicts SUMO delay. Fits the assignment's "Compare different models ... optimization difficulty, computational cost,
    and solution quality."
21. Run, write up results → Michael+Noah.

**G. Report + package**
22. Rehearsal question list → Michael+Noah.
23. Write Data + Setup sections: corridor, sources, provenance table (measured/derived/assumed), SUMO setup, validation.
24. Collect everyone's sections + Contributions lines; assemble report (8–12 pp); draft out, fixes back.
25. Code package: pipeline + their optimizer + README; Ross does the rerun test.
26. Submit: PDF → Canvas; package → cai.d@wustl.edu, cc all.

## 6. Can start now without Michael+Noah
Items 9, 10, 12, 13, 14 (all of C except the optimizer adapter), the counting sheet for 16, and Data/Setup outline (23).
Blocked on them: 11 (format), 18 (their plans), 20 (Study 1 scope agreement).

## 7. Risks
- Their format unknown → adapter isolates it.
- SUMO network cleanup (turn bays, lanes) is the fiddliest manual step.
- Model is 2-phase; SUMO reality has turns/lefts → state as a simplification unless group adds left phases.
- "Current timing" baseline weak unless stopwatch → measure at least the cycle.

## 8. Specs (so the build is unambiguous)

### 8.1 Canonical corridor dataset (`build/corridor.json`)
- `meta`: dataset version, built-at, peak = "PM", which inputs are measured/derived/assumed (counts).
- `lights[]` in order N→S: `id` (County #), `name`, `lat/lon`, `cross_street`, and per approach `NB, SB` (Big Bend = main) and
  `EB, WB` (cross street = side): `q_vph`, `lanes`, `s_vph` (= lanes × sat-flow/lane), `turn_share {L,T,R}`, each with
  `source` ∈ {measured, derived, assumed}, `evidence` (text), `ref` (file/row).
- `links[]` between consecutive lights: `length_m` (OSM), `speed_mps` (posted: 30 mph N of Forsyth, 35 mph S), `tau_s` per direction.
- `params`: L, p, g_min, C_min, C_max, x_max, sat_flow_per_lane (all from `config/`, each tagged).

### 8.2 Canonical plan format (`plans/*.json`)
`{name, source (e.g. "equal-split" | "webster" | "estimated-current" | "michael-noah vX" | "sumo-tool" | "study1-sumo-loop"),
C, lights: {id: {g_main, offset_s}}, L, notes}`; converters to/from their format live in `plans.py` only.

### 8.3 How v1 numbers are derived (per option-b-data-plan.md)
- Big Bend NB/SB q at each light: County peak-hour volume (two-way) × assumed direction split 55/45 (PM peak direction = to be
  set from the count's peak time; assumed, sensitivity-tested).
- Cross-street q: FPP E/W and Clayton Rd E/W from County counts (two-way peak, split 55/45); Forsyth + Wydown from MoDOT 2025 AADT ×
  local peak-hour factor (median of County stations' PkHrVol/AWT on this corridor ≈ 9–11%), then split.
- Turn shares: bounded by flow balance between adjacent Big Bend stations; remaining shares assumed (left 10–15%, right 10–15%).
- L = 4 s per phase (ITE yellow at 30–35 mph ≈ 3.5–4 s + all-red); sat flow 1800 veh/h/lane; p = 0.8, g_min, C range, x_max from the
  model notes. All in `config/assumptions.toml` with evidence text.
- Year mismatch accepted (no adjustment).

### 8.4 SUMO setup
- Install `eclipse-sumo` via pip (sumo, netconvert, sumolib, traci).
- Network: `netconvert` from the OSM extract already downloaded (tiles in scratchpad → copy to `data/raw/osm/`), cropped to Big
  Bend from north of Forest Park Pkwy to south of Clayton Rd plus short cross-street stubs; map SUMO tls ids → County ids; check lanes
  and turn bays against street view (manual, recorded in a patch file so it's reproducible).
- Demand: flows from corridor.json (+ turn shares) via SUMO route tools; 15-min warm-up + 60-min PM peak.
- Signals: 2-phase programs per plan (main green, yellow/all-red, side green, yellow/all-red) with offsets.
- Metrics: total delay (veh-h/h, from tripinfo time loss), stops, throughput; per approach too. Seeds: 10 per plan.
- Validation: simulated vs County peak volumes on Big Bend, GEH statistic (standard traffic-model check; GEH < 5 = good).

### 8.5 Study 1 design (working version, group to confirm)
- (i) Formula: their optimizer's plan. (ii) Simulator-in-the-loop: derivative-free optimizer (e.g. Nelder-Mead / CMA-ES via SciPy)
  over the same knobs, objective = mean SUMO delay over a few seeds, fixed evaluation budget.
- Compare: SUMO delay of both (more seeds), wall-clock/evaluations, and how well formula delay predicts SUMO delay across many plans
  (scatter + correlation). Maps to the assignment's model-comparison study.

### 8.6 Field session (measured v2)
- 4 people, one per light, same PM hour (e.g. 4:30–5:30). Sheet per light: 15-min blocks × approach (NB/SB/EB/WB) × movement (L/T/R)
  tallies; stopwatch: green/yellow/red per direction for ≥5 cycles; clock time (synced phones) each Big Bend green starts → offsets;
  note protected left arrows if any. Minimum fallback: 15 min at one light → cycle length.

### 8.7 Report pieces we write
Data (corridor, sources, provenance table, figures: map + counts), Setup (SUMO network/demand/signals, validation GEH), Study 1
results, README, Contributions line; plus assembling everyone's sections.
