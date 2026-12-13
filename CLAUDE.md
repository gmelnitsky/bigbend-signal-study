# Repo: bigbend-signal-study (CSE 5403 team project)

Private GitHub repo **gmelnitsky/bigbend-signal-study**, shared with the team. Everything for the CSE 5403 traffic-signal project:
team plan, course files, call guides, notes, all data (County timing sheets + turning counts, public sources), the data + SUMO
pipeline, the browser mini-simulator, results, and the public progress site https://bigbend-signal-study.pages.dev (built from
`pipeline/build/site`).

**Start here:** this file (context + STATUS log below), then `pipeline/README.md` (how the pipeline works, every modelling call).

- **Run it:** `cd pipeline && ./run_all.sh` (makes its own venv with eclipse-sumo; regenerates `build/`).
- **Not in the repo** (see `.gitignore`): `pipeline/.venv/`, `pipeline/build/runs/` (280 MB raw SUMO run output, rebuilt by
  `run_all.sh`), and the 136 MB Concordia Phases 2-5 plans PDF (over GitHub's 100 MB limit; public Clayton document, unused).
- **Gabriel's working copy** lives in `~/Fall26/courses/cse5403/project`; `tools/sync.sh` copies it here and pushes.
  If you push changes here, tell Gabriel so his next sync pulls them first.
- Paths in the log below are relative to this repo root (the old folder `project/` = this root).

---

# CSE 5403 final project: Traffic signal timing for a real corridor

Course: CSE 5403 (CSE543T) Algorithms for Nonlinear Optimization, Prof. Yixin Chen, WashU, Fall 2026.
Registered title (Google Sheet, Oct 17): **"Traffic signal timing for a real corridor"**. The corridor itself is NOT fixed
(Project.pdf: "The topic can be a temporary one and changed later if necessary").

**Read this file first, then `STATUS` below.** Update the STATUS log at the end of every session.

## The team and who does what

| Who | Job | Talk? |
|---|---|---|
| Ross Goldberg | Literature review (Webster, Allsop, TRANSYT, MAXBAND, survey, SUMO) · Abstract, Intro, Related work, References · README rerun test | Presents the opening (~5 min) |
| Michael Xu + Noah Benschine | The model (why it's nonconvex), optimizer on real data, solver comparison (Study 2), sensitivity + constraint multipliers · Technical details, Results, Discussion · own the slide deck | Present model + results (~12 min) |
| **Gabriel ("Gavi") + Diego Gonzalez** | **DATA**: counts, distances, lanes, current timing from the City · SUMO network + plan→SUMO pipeline · Study 1 (simulator-in-the-loop vs formula model) · Data/Setup sections · assemble report, code package + README, **submit** | No talk (bigger build job) |

Team rules (from the plan): one shared repo/folder; post "sent: <file>" in the chat for each hand-off; say so the day before if late;
everyone writes their own Contributions line (Project.pdf: missing it "may lower the scores of all team members").

## Deadlines and hand-offs (from team/Traffic-Project-Plan.pdf)

| Date | From → To | What |
|---|---|---|
| Nov 13 | Gavi + Diego → City | Ask for current cycle, splits, offsets (cc group). **Was not done as of Nov 16.** |
| Nov 14 | Michael + Noah → Gavi + Diego | Data template + plan-file format |
| Nov 15 | Ross → Michael + Noah | Summary of existing models; Webster cycle recipe (baseline) |
| **Nov 17** | **Gavi + Diego → Michael + Noah** | **Corridor data + SUMO network (MAIN GATE)** |
| Nov 18 | Michael + Noah → Gavi + Diego | Optimized plans to simulate |
| Nov 19 | Gavi + Diego → Michael + Noah | Current-timing plan (City or stopwatch) |
| Nov 20 | Gavi + Diego → Michael + Noah | SUMO results for every plan |
| Nov 21 | Ross → Michael + Noah | Intro + related-work slides |
| Nov 22 / 23 | Michael + Noah → all | Full deck / rehearsal (Gavi + Diego send likely questions) |
| Nov 24, Dec 1, Dec 3 | class | Presentations, 15–20 min, slot TBD on Canvas |
| Nov 30 | Gavi + Diego → Michael + Noah | Study 1 results |
| Dec 7 | Michael + Noah → all | Final tables + figures frozen |
| Dec 10 | everyone → Gavi + Diego | Report sections + Contributions lines |
| Dec 11–12 | Gavi + Diego ⇄ all | Draft out Dec 11, fixes back by Dec 12 noon; Ross does README rerun test |
| **Dec 13, 11:59pm** | **Gavi + Diego** | **Report PDF (8–12 pp) → Canvas; code → TA cai.d@wustl.edu, cc all. No extensions.** |

Still undecided in the plan: corridor (Hampton vs near campus) · AM, PM or both · left-turn arrows now or future work ·
objective delay only or delay + stops.

## The model (Michael's formulation, Nov 10 meeting prep)

- Decision variables: **C** = cycle length shared by all lights (s); **gᵢ** = main-road green at light i (side gets C − L − gᵢ);
  **offset** of each light (the green-wave stagger).
- Data: arrival rates qᵢₐ (counts/h ÷ 3600), saturation flow sᵢₐ (~1800 veh/h/lane), lost time L (~4 s/phase → 8 s for 2 phases),
  platoon share p (e.g. 0.8), distances → travel time τᵢ between lights.
- Objective: total delay = Webster delay (side streets, corridor ends; 3rd term dropped) + platoon delay (where offsets matter).
- Constraints: capacity x = qC/(sg) < 1 (becomes linear when multiplied out), min greens, C between Cmin and Cmax.
- Why it fits the class: nonlinear (Webster blows up as x → 1) and nonconvex (offsets wrap around the cycle → many local minima).
- Validation: run every plan in **SUMO** (several seeds), compare to baselines: (1) current timing, (2) equal split,
  (3) Webster per light, no coordination, (4) SUMO's built-in tools (splits + green-wave offsets).

## Files in this folder

| Path | What |
|---|---|
| `team/Traffic-Project-Plan.pdf` (source `team/plan.html`, built by `team/build_plan.py`) | The team timeline, roles, hand-offs. `plan-v1.html` = older version |
| `team/Traffic Light Timing — Meeting Prep & Problem Model.pdf` | Nov 10 meeting prep (by/for Michael): full model, prototype run, data plan, links. Text copy: `notes/meeting-prep-2026-11-10.txt` |
| `CSE5403-Project-Bare-Essentials.pdf` (source `guide.html`) | What must be handed in, tracks, report skeleton |
| `math-example/Traffic-Model-Worked-Example.pdf` | 2-light worked example of the model, MADE-UP numbers (`model.py`, `results.json`, `sweep.png`). My re-implementation, not Michael's `signal_opt.py` |
| `src/` | Course files: `Project.pdf/.txt` (assignment), lectures, `groups.csv` (topic sheet) |
| `data/hampton-2019/` | The 2019 Hampton Corridor Traffic Study PDF + extracted text (`study.txt`) |
| `pages/` | page images of the course PDFs |

## Corridor option A: Hampton Ave (south St. Louis), the current plan

Source: *Hampton Corridor Traffic Study*, prepared for City of St. Louis Board of Public Service by Engineering Design Source Inc.,
submitted June 10, 2019 (`data/hampton-2019/`; online at stlhills.com/wp-content/uploads/2020/10/Hampton-Corridor-Traffic-Study-Final.pdf).

- 7 signalized intersections, north → south: **Chippewa St, Bancroft Ave, Nottingham Ave, Eichelberger St, Holly Hills Ave,
  Loughborough Ave, Gravois Ave** (Hampton Ave/Germania St @ Gravois). Jamieson Ave is stop-controlled (no signal).
- 6 are on the City's coordinated system; **Gravois is run by MoDOT**.
- Peak-hour turning-movement counts, Feb–Mar 2019: AM 7:15–8:15, PM 4:30–5:30 (Figure 6, Appendix A).
- PM cycle length 140 s; analysis in Synchro 10; delay/LOS/queues per approach in Appendix E (= a "current conditions" check for SUMO).
- 2 through lanes each way; 5 lanes (with center left-turn lane) Chippewa→Lansdowne; dedicated lefts at Eichelberger, Jamieson,
  Willmore Park entrance. Study proposed a "road diet": check street view for whether it was built.
- Missing, must ask the City: green splits, offsets, yellow/all-red, AM/PM plans, left-turn phasing.

**Who to call:** City of St. Louis Traffic and Lighting Division, **(314) 647-3111**, Mon–Fri 8:00–4:30;
email stlstreetdept@stlouis-mo.gov (stlouis-mo.gov traffic division + signal-problem pages, checked Nov 16).

**The exact request:** for the 6 City signals (Chippewa → Loughborough), the current **signal timing sheets / timing cards or the
Synchro file**, which contain: cycle length (C), green splits (gᵢ), offsets, yellow + all-red times (lost time L), AM and PM peak
plans, and whether any light has protected left-turn arrows / the phase order. Fallbacks: is the cycle still ~140 s, coordinated all day
or peak only? Bonus: was the road diet built?

Call script: "Hi, I'm a student at WashU doing a class project on traffic-signal timing along Hampton Avenue, from Chippewa down to
Loughborough. Could I get the current signal timing for those six signals, meaning cycle length, green splits, offsets, and
yellow/all-red times, for the AM and PM peak plans? The signal timing sheets or the Synchro file would be perfect. Who's the right
person to send that request to?"

## Corridor option B: near campus, Forsyth Blvd & Big Bend Blvd (Gabriel's idea, Nov 16)

West end of campus, near the Chabad and the rec center. Discussed Nov 16, **not decided; needs the group's OK.**
- Allowed: title doesn't name a street, corridor still "undecided" in the plan, and "corridor near campus, counted ourselves" was already the backup.
- Must be a **row of 3–5 signals** including Forsyth & Big Bend (along Forsyth or Big Bend), not that one intersection alone:
  one light has no offsets, so the problem collapses to single-intersection Webster, which is weak for a nonlinear-optimization class.
  Which neighbouring signals: NOT looked up yet, check a map, don't guess.
- Who runs the signals: probably **not** the City of St. Louis (it's in the county, Clayton / University City area). Likely
  St. Louis County Transportation or the municipality. **Unverified**, look up before calling.
- Data: count it ourselves, one person per intersection for one weekday rush hour (e.g. PM 4:30–5:30), cars per direction in
  15-minute blocks, plus stopwatch green/red times. St. Louis Regional Data Exchange has St. Louis County traffic-count datasets
  (rdx.stldata.org). Distances/lanes from Google Maps / OSM + walking it.
- Cost: main gate would slip from Nov 17 to ~Nov 19; squeezes Michael + Noah before the Nov 22 deck.
- Offered next steps: draft the group proposal message, look up the signals + operating agency, make a counting sheet.

## Other data sources (from the meeting prep)

MoDOT Data Zone (modot.org/modatazone/traffic: daily traffic by direction, hourly) · St. Louis RDX (County / St. Charles counts) ·
SUMO traffic-light docs (sumo.dlr.de/docs/Simulation/Traffic_Lights.html) · OSM → SUMO via its web wizard.

## Rules for working on this

- Gabriel's standing rule: course text (Project.pdf etc.) is copied word for word; ask before changing substance.
- Don't send anything to the group, City or County without him saying so. Drafting an email = save to Outlook Drafts (Sandy 2).
- Never present made-up numbers as real: the worked example and prototype use invented data.

## STATUS (newest first)

- **2026-12-13 (afternoon) · Gabriel's end sections typed into the Google Doc** (Sandy 2, key by key): Recommendations paragraph replaced the placeholder, new Conclusion (Heading 1, after Recommendations), his Contributions line after Michael's (name bold). Text = his report/End-Sections-Draft-Short-v2.docx with only his approved typo fixes; formatting checked against neighbours. Abstract already fixed by a teammate. Diego writes his own line. Still: code package to TA + Canvas PDF by 11:59pm.
- **2026-12-13 (due tonight 11:59pm) · Read the team's Google Doc "Final Report CSE 5403"** (open in Sandy 2; read via its /mobilebasic page). All 9 required sections present. Results numbers match pipeline/build. Gaps found: abstract still quotes old Nov 17 numbers (29%/23% stops/+5% Nelder-Mead) vs body 40.7% and inconclusive 1.05%; Recommendations = placeholder; Contributions missing Gabriel + Diego; 100 vs 30 SLSQP starts unexplained; p=0.8 vs 52% cap; 'SQLP' typo. Code package to TA not yet sent.
- **2026-11-19 · Corrected Study 1.** The current comparison uses ten paired, held-out route and driving draws on the rebuilt network. Simulator search averaged 145.0 veh-h/h and the formula stand-in averaged 146.5. The paired saving was 1.54 veh-h/h with a 95% interval from −0.21 to +3.29. The County-derived demand-adjusted and nominal fixed-time references averaged 247.0 and 400.9. Use the [Study 1 results](pipeline/build/report/study1.md), [plan comparison](pipeline/build/report/results.md), and [per-draw CSV](pipeline/build/site/held-out-runs.csv) for presentations. Earlier entries record results from previous model versions. Study 2 awaits the team's optimizer.

- **2026-11-17 (saved)**: Project committed + pushed to private gmelnitsky/Fall26 (commit d7e3a51). project/.gitignore excludes
  pipeline/.venv, pipeline/build (regenerable), the 142 MB Concordia plans PDF, and course files (/src, /pages).
- **2026-11-17 (Simulation + Code)**: Button/page renamed "Simulation + Code" (https://bigbend-signal-study.pages.dev/code). Has: live
  browser mini-simulator (pipeline/sim/core.js engine + ui.js; signal programs verified identical to SUMO's; mini vs SUMO rank
  agreement 0.77, delays ~half of SUMO's, County plan ranked 3rd vs 5th), Gabriel's 5 SUMO screenshots (data/screenshots/, taken
  via sumo-gui in Docker + noVNC since macOS has no X11), originals, all code. He only wanted 2-3 quick screenshots; don't over-engineer.
- **2026-11-17 (code page)**: Site has a Code page (https://bigbend-signal-study.pages.dev/code, generator pipeline/src/code_page.py):
  every program/setting/data file by workflow step (collapsible, line numbers, raw view, zip download) + "Original source files":
  the 4 County PDFs exactly as emailed (verified byte-identical, published at Gabriel's request) and raw online downloads with source
  URLs. _headers makes code files open as text.
- **2026-11-17 (site explain buttons)**: Each website section (and the summary) now has a collapsible "Explain this section" block
  with the plain-English walkthrough (text in pipeline/src/site_explain.py, numbers filled from results). Beginner PDF = pipeline/docs/
  Where-We-Are.pdf (non-technical, section by section). Pipeline NOT yet committed to the Fall26 repo (offered; awaiting his OK).
- **2026-11-17 (site style)**: Tried a LaTeX/KaTeX version of the site; Gabriel chose the OLD plain-text version ("not so mathematical
  yet, that's not my job"). Site + generator reverted to plain text (verified identical to old deploy). Don't add math typesetting.
- **2026-11-17 (public site)**: Group progress site LIVE (public) at https://bigbend-signal-study.pages.dev (Cloudflare Pages project
  bigbend-signal-study; generated by pipeline/src/site_page.py -> build/site; redeploy cmd at end of run_all.sh). Gabriel wants it
  plain: white/black Times New Roman, one-line briefs, data + procedures, no write-ups. Beginner PDF: pipeline/docs/Where-We-Are.pdf.
- **2026-11-17 (FINAL 10-seed results, build complete)**: study1-sumo-loop 169.9±5.6, formula-optimum-standin 178.9±3.5,
  sumo-coordinated 203.3, webster 225.7/230.2, county-current 251.3±3.0, equal-split 310.4 veh-h/h. Validation 6/6 GEH<5.
  Study 1: formula vs SUMO rank correlation weak (Spearman 0.19, 30 random feasible plans); SUMO-loop Nelder-Mead 120 evals
  (7 min) beats formula optimum (1.3 s) by ~5%. Tables/figures in pipeline/build/report/ + build/study1/.
- **2026-11-17 (BUILT: pipeline/)**: Full data+SUMO pipeline in `pipeline/` (READ pipeline/README.md). One command `./run_all.sh`.
  Gabriel got County timing sheets for all 4 signals (PDFs, saved in pipeline/data/measured/county-timing/) incl. PM pattern 37
  (C=120, offsets 10/44/68/23) AND turning-movement counts (Forsyth 2017, FPP 2021 [scanned, hand-transcribed + verified vs printed
  totals], Wydown 2025, Clayton 2026). All 16 approach volumes + turn shares now MEASURED (5-6 PM). Key modelling calls (in README):
  generated network (OSM version jammed), SUMO runs County NEMA sequence scaled to plans with left arrows sized to demand, model
  L and s computed along the real phase sequence (flag to Michael+Noah), RTOR, 90 m bays (assumed), mid-block balancing flows.
  Validation: 6/6 interior approaches GEH<5. 4-seed results: formula-optimum-standin 180 veh-h/h vs County current 250 (-28%),
  SUMO coord 202, Webster 223-230, equal split 303. formula-optimum is OUR stand-in (src/formula.py) until signal_opt.py arrives.
  Study 1 script: src/study1.py. Still open: M+N format/code; group sign-off; left arrows decision now informed by real data.
- **2026-11-17 (decisions)**: Lights = Big Bend FPP(051)→Forsyth(040)→Wydown(063)→Clayton Rd(034) (most data); PM peak; code in
  `project/pipeline/`; left arrows = future work; objective = delay only. Plan complete in `notes/my-part-plan.md` §0 + §8. Ready to build.
- **2026-11-17 (full plan)**: Planning session done → `notes/my-part-plan.md` (assignment reqs quoted, our role, model inputs,
  changeable pipeline architecture, ordered work A–G, open decisions). Nothing built. Waiting on his OK + group decisions.
- **2026-11-17 (his preference)**: Gabriel: drop dates/deadlines from planning ("we will be fine"); present work as an ordered list only.
- **2026-11-17 (plan agreed)**: Evidence-based placeholders for data gaps, tagged measured/derived/assumed, transparent in report.
  Full plan: `notes/option-b-data-plan.md`. Year mismatch of counts accepted (don't adjust). Nothing built yet.
- **2026-11-17 (deep search, done)**: Exhausted public sources (County/MoDOT/EWG/Clayton meeting archive + SharePoint project folders/Wayback/
  UCity/actalux transcripts/CBB/explosion run). NO public timing or turning counts. Leads that need a person: (1) Clayton planner Ryan
  Helle rhelle@claytonmo.gov, 314-290-8450 → "conceptual traffic analysis for the Big Bend Overlay District" (WashU fields, counts
  Jan 24-25 2024, Big Bend/Forsyth + Big Bend/Wydown); (2) County Traffic Ops H2@stlouiscountymo.gov → timing sheets 051/040/063/034;
  County PM named in 2022 Big Bend signal RFQ: Kori Neely, P.E. AR-1675 (2018 bid) modified controller phasing at 5 Big Bend
  intersections. Sandy 2 blocked by Clayton's Akamai (not Tor; likely the recording gateway's TLS); Gabriel's own Firefox works.
  Emails drafted in chat, NOT yet saved to Outlook (awaiting his go).
- **2026-11-17 (research, no-call)**: Pulled public data → `data/forsyth-bigbend/` (README there). County owns all Big Bend signals
  (051 FPP, 040 Forsyth, 063 Wydown, 034 Clayton Rd, 045 Kingsbury, 037 Delmar); County road counts mostly 2026; MoDOT AADT/lanes/speeds;
  OSM spacing. NOT public: timing + turning counts. Call guide PDF updated: one ask (timing sheets for 051/040/063/034) + optional
  turning counts; back page = have/missing. Proposed corridor (my suggestion, not group-confirmed): Big Bend FPP→Clayton Rd.
- **2026-11-17 (call made)**: Gabriel called (314) 615-8538, got forwarded around, left voicemails for a "John Jenison" (as heard;
  out today; a MoDOT doc names a County technician "Jonathan Dennison", possibly him, unverified). Right office, verified on the County
  site: Transportation & Public Works, **Operations Division → Traffic Operations** (does signal programming/coordination + traffic
  counts): 314-615-8538, **H2@stlouiscountymo.gov**, 1050 N. Lindbergh Blvd 63132, Mon–Fri 7:00–3:30. County traffic-counts
  interactive map (possible source for file #2): stlcogis.maps.arcgis.com/apps/webappviewer/index.html?id=371d67e0ccbe459c809c134ca5b8aefe.
  Records route: recordsrequest.stlouiscountymo.gov (Sunshine request).
- **2026-11-17 (decision)**: Gabriel CHOSE OPTION B (Forsyth & Big Bend). Call guide PDF made: `calls/Option-B-Call-Guide.pdf`
  (source `calls/option-b-call-guide.html`), REMADE to 1 page at his request: just 2 file asks (timing sheets/Synchro for Big Bend Forest Park Pkwy→Clayton Rd; any recent turning counts). He felt 11 questions was unreasonable for busy staff: keep asks to 1–3 files.
  A Hampton/City email was opened in Outlook compose (Sandy 2) but NOT deliberately saved; it may have auto-saved to Drafts, so delete it.
  Group not told yet about the switch. Next: his call results → follow-up email draft + group message.

- **2026-11-17 (option B research, unfinished)**: Signals along the two roads, from OpenStreetMap (map data, not yet confirmed on the
  ground). **Big Bend, N→S:** Delmar · Kingsbury · Forest Park Pkwy · **Forsyth** · Wydown · Clayton Rd · Ethel · Wise.
  **Forsyth, W→E:** (a signal near Hanley/-90.330, cross street unnamed in OSM) · Bland Dr · Asbury Ave · **Big Bend** · Wallace Dr ·
  Wrighton Way · Skinker. Agency: likely **St. Louis County Transportation & Public Works, (314) 615-8538**, online portal
  csportal.stlouiscountymo.gov (County ran a Big Bend signal-design project Shrewsbury→Delmar). Unverified who runs the Forsyth
  signals inside campus/Clayton. The rewritten call script for option B was not delivered yet (interrupted by music HW).
- **2026-11-17**: Caught up again (main-gate day). No new files since Nov 16; no record of the City call, the A-vs-B decision,
  or the Nov 14 data template from Michael + Noah arriving. Gave Gabriel the call script + his to-do list.

- **2026-11-16**: Caught up. City NOT contacted yet (Nov 13 hand-off missed); main gate Nov 17 tomorrow. Found + verified the City
  number, wrote the exact data request and call script (above), saved the Hampton study into `data/`. Gabriel floated switching to a
  near-campus corridor at Forsyth & Big Bend (option B): advised a 3–5 signal row, needs group sign-off, agency unverified.
  Next: Gabriel decides A vs B with the group → then either call the City (A) or look up signals/agency + make count sheets (B).
- **2026-12-09**: Diego's PR #1 ("Correct and reproduce the Big Bend Study 1 comparison") approved + merged into main (351bf93) at Gabriel's request, and copied back into this working folder so sync.sh won't overwrite it. Headline: signal coordination (offsets) saves ~32 veh-h/h; simulator tuning only ~1% over the formula plan (CI includes 0). Diego: lead the report with coordination.
