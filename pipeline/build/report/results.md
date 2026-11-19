# SUMO plan comparison

Composite weekday 5–6 p.m. scenario, 10 paired held-out draws. Delay values show mean ± standard deviation across draws.

| plan | cycle (s) | delay (veh-h/h) | arrivals/h | approach halts/h | formula (veh-h/h) |
|---|---|---|---|---|---|
| Simulator search | 124.4 | 182.4 ± 13.6 | 7868 | 9512 | 123.2 |
| Formula stand-in, variable cycle | 124.2 | 183.1 ± 14.5 | 7863 | 9518 | 121.6 |
| Formula, splits and offsets | 150.0 | 197.7 ± 12.5 | 7867 | 8823 | 129.3 |
| Formula, offsets only | 150.0 | 200.8 ± 12.1 | 7865 | 8918 | 130.1 |
| SUMO coordination | 150.0 | 229.4 ± 13.1 | 7822 | 8786 | 136.8 |
| Webster, per-light cycles | 150.0 | 235.4 ± 19.8 | 7813 | 10150 | Different cycles |
| Webster, shared cycle | 150.0 | 237.0 ± 11.7 | 7847 | 9014 | 160.5 |
| County-derived, demand-adjusted | 120.0 | 254.6 ± 23.0 | 7773 | 10185 | Outside formula range |
| Formula, splits only | 150.0 | 262.3 ± 13.2 | 7805 | 9049 | 158.4 |
| Equal split | 150.0 | 346.6 ± 23.5 | 7684 | 8922 | Outside formula range |
| County-derived, nominal splits | 120.0 | 413.8 ± 23.1 | 7523 | 10548 | Outside formula range |

## Monitoring and travel times

Queues and halts cover the monitored stop-line lanes. Through-corridor travel times use arrivals within the window and include entry wait.

| plan | on road at end | waiting to enter at end | teleports | max monitored queue (m) | NB travel (s) | SB travel (s) |
|---|---|---|---|---|---|---|
| Simulator search | 372.2 | 76.0 | 0.0 | 72.6 | 321.4 | 340.4 |
| Formula stand-in, variable cycle | 374.2 | 77.7 | 0.0 | 72.6 | 315.3 | 339.8 |
| Formula, splits and offsets | 384.1 | 72.7 | 0.0 | 72.6 | 365.1 | 365.5 |
| Formula, offsets only | 383.2 | 76.4 | 0.0 | 72.6 | 362.1 | 365.2 |
| SUMO coordination | 372.5 | 123.7 | 0.0 | 72.5 | 420.6 | 320.9 |
| Webster, per-light cycles | 408.4 | 113.9 | 0.0 | 72.6 | 355.1 | 375.9 |
| Webster, shared cycle | 413.1 | 97.0 | 0.0 | 72.6 | 411.7 | 393.8 |
| County-derived, demand-adjusted | 497.5 | 72.8 | 2.3 | 72.6 | 382.6 | 431.4 |
| Formula, splits only | 435.2 | 114.7 | 0.0 | 72.5 | 411.9 | 388.4 |
| Equal split | 558.9 | 118.0 | 4.4 | 72.6 | 421.2 | 664.3 |
| County-derived, nominal splits | 695.3 | 157.6 | 2.6 | 72.7 | 384.4 | 730.9 |
