# Option B data plan: placeholders for the gaps (PLANNING, nothing built)

Agreed in conversation with Gabriel, 2026-11-17. Corridor = Big Bend Blvd around Forsyth (County signals).
Data already pulled: `data/forsyth-bigbend/` (see its README). Not yet shared with the group.

## Principle
Fill each data gap with an **evidence-based estimate**, tag every number as **measured / derived / assumed**,
and be transparent in the report. Michael + Noah's sensitivity analysis tests how much the assumed inputs matter.
Group (esp. Michael + Noah) should agree before estimates go into the report.

## What we have
- Signals, owner (County), IDs, spacing → travel times τ (County inventory + OSM)
- Lanes / speeds → saturation flow s (~1800 veh/h/lane, standard) (MoDOT + OSM)
- Big Bend volumes at each light, daily + peak hour (County counts; mostly 2026, Forsyth 2018)
- Forest Park Pkwy and Clayton Rd cross-street counts (County; Clayton Rd 2017)
- SUMO network: buildable from OpenStreetMap (no gap)

## Gaps and the agreed placeholder for each
| Gap | Placeholder | Evidence | Tag |
|---|---|---|---|
| Side-street peak volumes (Forsyth, Wydown) | MoDOT 2025 AADT × local peak-hour factor | Local factor from County stations: 1634/17006 ≈ 9.6%, 2178/24217 ≈ 9.0%, 2039/18456 ≈ 11% | derived |
| Direction split on Big Bend + side streets | ~55/45 peak direction | standard engineering assumption | assumed (sensitivity-test) |
| Turning splits | bounded by flow balance between adjacent count stations (e.g. Big Bend 24,217 N vs 25,487 S of Forsyth); SUMO route tools from counts; remaining shares assumed (e.g. 10–15% left) | County counts | derived / assumed |
| Lost time L (yellow + all-red) | ~4 s per phase | ITE yellow formula at 30–35 mph ≈ 3.5–4 s + 1–2 s all-red | derived |
| Current timing (cycle, splits, offsets) | Best: 15-min stopwatch at one light (coordinated lights share one cycle) or full field session. Else: report results vs equal-split / Webster / SUMO-tool baselines and call the "current" baseline estimated | none public | measured (if stopwatch) / assumed |

**Year mismatch (2018 vs 2026 counts): accepted as is (Gabriel, Nov 17). Don't adjust.**

## Transparency mechanics
- Provenance table in the report (value, source, measured/derived/assumed).
- "source" column in every data file handed to Michael + Noah.
- Sensitivity analysis on assumed inputs (Michael + Noah).
- SUMO sanity check: simulated Big Bend volumes vs County peak counts.

## Still to get from people (would replace placeholders)
- County Traffic Ops (H2@stlouiscountymo.gov, 314-615-8538): timing sheets for signals 051/040/063/034. Voicemail left for "John".
  Named PM in 2022 Big Bend signal RFQ: Kori Neely, P.E.
- Clayton planner Ryan Helle (rhelle@claytonmo.gov, 314-290-8450): "conceptual traffic analysis for the Big Bend Overlay District"
  (WashU fields, counts Jan 24–25 2024, Big Bend/Forsyth + Big Bend/Wydown).
- Both emails drafted in chat, not yet saved to Outlook.
