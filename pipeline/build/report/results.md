# SUMO plan comparison

Composite weekday 5–6 p.m. scenario, 10 paired held-out draws. Delay values show mean ± standard deviation across draws.

| plan | cycle (s) | delay (veh-h/h) | arrivals/h | approach halts/h | formula (veh-h/h) |
|---|---|---|---|---|---|
| Simulator search | 125.5 | 145.0 ± 6.3 | 7930 | 9428 | 128.8 |
| Formula stand-in, variable cycle | 125.5 | 146.5 ± 8.2 | 7929 | 9411 | 128.4 |
| Formula, offsets only | 150.0 | 160.9 ± 3.8 | 7944 | 8772 | 135.5 |
| Formula, splits and offsets | 150.0 | 163.5 ± 6.2 | 7941 | 8734 | 134.9 |
| SUMO coordination | 150.0 | 164.8 ± 5.5 | 7942 | 8675 | 141.8 |
| Webster, per-light cycles | 103.9–150.0 | 167.5 ± 4.1 | 7954 | 9786 | Different cycles |
| Webster, shared cycle | 150.0 | 192.9 ± 5.4 | 7949 | 9099 | 169.3 |
| Formula, splits only | 150.0 | 194.6 ± 7.7 | 7944 | 9123 | 168.0 |
| County-derived, demand-adjusted | 120.0 | 247.0 ± 15.0 | 7804 | 10068 | Outside formula range |
| Equal split | 150.0 | 341.4 ± 16.8 | 7726 | 8817 | Outside formula range |
| County-derived, nominal splits | 120.0 | 400.9 ± 16.0 | 7565 | 10367 | Outside formula range |

## Monitoring and travel times

Queues and halts cover the monitored stop-line lanes. Through-corridor travel times use arrivals within the window and include entry wait.

| plan | on road at end | waiting to enter at end | teleports | max monitored queue (m) | NB travel (s) | SB travel (s) |
|---|---|---|---|---|---|---|
| Simulator search | 380.7 | 0.1 | 0.0 | 72.6 | 316.6 | 348.8 |
| Formula stand-in, variable cycle | 383.5 | 0.1 | 0.0 | 72.6 | 316.7 | 351.1 |
| Formula, offsets only | 378.7 | 0.2 | 0.0 | 72.6 | 365.6 | 365.3 |
| Formula, splits and offsets | 385.4 | 0.3 | 0.0 | 72.6 | 368.6 | 372.9 |
| SUMO coordination | 368.8 | 0.1 | 0.0 | 72.5 | 420.1 | 330.2 |
| Webster, per-light cycles | 389.8 | 0.1 | 0.0 | 72.6 | 365.5 | 395.7 |
| Webster, shared cycle | 417.3 | 0.3 | 0.0 | 72.6 | 418.9 | 418.3 |
| Formula, splits only | 418.0 | 0.3 | 0.0 | 72.6 | 414.7 | 416.2 |
| County-derived, demand-adjusted | 492.3 | 54.2 | 1.4 | 72.6 | 376.1 | 444.4 |
| Equal split | 560.3 | 93.4 | 3.7 | 72.6 | 419.9 | 673.7 |
| County-derived, nominal splits | 680.4 | 139.1 | 2.9 | 72.7 | 380.9 | 710.7 |
