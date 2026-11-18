# Option B data: Big Bend Blvd around Forsyth (pulled 2026-11-17, all public)

- county-signals.csv: St. Louis County signal inventory (ArcGIS, STLCO_Transportation_Assets ... FeatureServer/40). All Big Bend lights Delmar→Dale are County-owned. Forsyth east of Big Bend (Asbury/Wallace/Wrighton/Skinker) NOT in it.
- county-counts-corridor.csv: County count history (FeatureServer/14) at the Big Bend corridor stations. AWT = average weekday traffic; peak hour time has no AM/PM in this table (8:00 = AM, 2/4/5:00 = PM per the locations layer). Station 1064 2018 Max24 = 2603 is a data-entry error.
- stlco_traffic_counts_corridor.csv: all 65 count stations in the area (subagent pull).
- modot_aadt_2025_corridor.csv: MoDOT 2025 segment AADT, lanes, speed (mapping.modot.mo.gov TrafficInfoSegAADT).
- osm-signals-spacing.txt (+ osm_signals_spacing.py): signal positions, straight-line spacing, lane/speed tags from OpenStreetMap.
- ewg_cong_2024.pdf: East-West Gateway 2024 congestion report (Forest Park Pkwy WB PM near Big Bend, p. 23).

NOT public anywhere searched: signal timing (cycle, splits, offsets, clearance), turning-movement counts.
Lead not opened: 2024 WashU athletic-fields traffic study (Big Bend/Wydown, counts Jan 24-25 2024) in City of Clayton Plan Commission packets; claytonmo.gov blocks automated access (also blocks Sandy 2).
