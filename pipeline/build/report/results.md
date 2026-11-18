# Plan comparison (SUMO, corridor delay in the PM peak hour)

| plan | cycle (s) | SUMO delay veh-h/h | stops/veh | throughput veh/h | formula delay veh-h/h | seeds | source |
|---|---|---|---|---|---|---|---|
| study1-sumo-loop | 124.72178981894406 | 169.9 ± 5.6 | 1.69 | 7861 | 115.1 | 10 | Study 1: Nelder-Mead on SUMO delay (120 evaluations x 2 seeds), warm start = formula optimum |
| formula-optimum-standin | 124.835 | 178.9 ± 3.5 | 1.74 | 7854 | 114.2 | 10 | stand-in for Michael+Noah: formula model, multistart SLSQP (formula.py) |
| sumo-coordinated | 150.0 | 203.3 ± 3.7 | 1.62 | 7842 | 128.6 | 10 | baseline: SUMO tlsCoordinator.py offsets on the common Webster plan |
| webster-per-light | 150.0 | 225.7 ± 4.4 | 2.01 | 7825 | n/a | 10 | baseline: Webster (1958) cycle + splits per light, uncoordinated |
| webster-common | 150.0 | 230.2 ± 3.8 | 1.77 | 7858 | 145.8 | 10 | baseline: common Webster cycle, Webster splits, offsets 0 |
| county-current | 120 | 251.3 ± 3.0 | 2.26 | 7852 | 963.2 | 10 | MEASURED: St. Louis County timing sheets, pattern 37 (PM weekday) |
| equal-split | 150.0 | 310.4 ± 8.4 | 2.28 | 7769 | 1830.3 | 10 | baseline: equal green to main and side, common Webster cycle, offsets 0 |
