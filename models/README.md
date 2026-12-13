# Comparing coordination strategies

The report's bandwidth comparison uses the historical v3 corridor inputs and the two-phase formula with an 80% platoon share. The four lights run south from Forest Park Parkway to Clayton Road. Each green serves either Big Bend or the cross street. Lost time varies by intersection, the common cycle ranges from 60 to 150 seconds, and the maximum degree of saturation is 0.90.

| Strategy | Decision | Report reconstruction (veh-h/h) | Updated v4 (veh-h/h) |
| --- | --- | ---: | ---: |
| Zero offsets | Optimize cycle and green splits with all signals starting together | 142.9 | 151.54 |
| MAXBAND | Maximize the flow-weighted sum of the two directional bandwidths as fractions of the cycle, with proportional splits | 126.3 | 132.69 |
| Multistart SLSQP | Minimize corridor delay over cycle, splits and offsets | 114.2 | 120.41 |

The [reconstruction](../results/report_comparison.json) matches the three estimates at the report's one-decimal precision. The best SLSQP cycle was 124.8 seconds. Its delay was 9.6% below MAXBAND and 20.1% below zero offsets. These are formula estimates. The report's Table 1 and Figure 1 use the [separate SUMO evaluation](../results/held-out-runs.csv).

## Why the two runs differ

The v4 export corrected the Forsyth split-phase capacity calculation. The earlier calculation pooled the dedicated left-turn lane with the through and right-turn lanes. The corrected calculation budgets time for each lane group and uses the more constrained group in each phase. Estimated effective cross-street saturation flows fell from **2,635 to 1,929 veh/h eastbound** and **2,765 to 2,024 veh/h westbound**. Those are the only differences in the inputs read by the two-phase solver. Swapping just those two numbers in the v4 input restores the v3 scores for zero offsets and SLSQP. [Historical v3 export](../results/optimizer_input_v3.json) · [Updated v4 export](../results/optimizer_input.json) · [Capacity correction](https://github.com/gmelnitsky/bigbend-signal-study/commit/f1a86d86ddff50debd277f4a280d05d0e042b674)

MAXBAND can return different timing plans with the same optimal bandwidth and different delays. On v3, the solver selected a Wydown offset of 27.92 seconds and the delay was 126.42 veh-h/h. The [report reconstruction](../results/report_maxband_plan.json) uses 28.25 seconds at Wydown to reproduce the report's 126.3. The rest of the timing plan and the 36.08-second southbound and 2.71-second northbound bands are the same. The driver checks that both bands fit within green at all four lights and that the plan attains the MILP optimum before it scores the delay. The original report's MAXBAND offsets and run log were unavailable.

## Reproduce the comparison

After [installing the dependencies](../README.md#run-the-code), run these commands from the repository root.

```sh
python models/compare_models.py --report --output build/report-comparison.json
python models/compare_models.py --input results/optimizer_input.json --output build/v4-comparison.json
python models/compare_models.py --example
```

The report command starts SLSQP at a 100-second cycle with 57-second main-road greens, as stated in the report. The v4 command starts with MAXBAND's cycle and greens, as in its [archived run](../results/comparison.json). Both default to 100 starts with seed 42 and vary the last three initial offsets. The first light anchors the common clock. After rebuilding the pipeline, use `--input pipeline/build/optimizer_input.json` to compare timing plans on a new export. The illustrative example uses a 70% platoon share and ten starts.

The [driver](compare_models.py) orders approaches as southbound, northbound, eastbound and westbound. New JSON outputs record the NumPy and SciPy versions, the initial cycle and greens, and the input file's SHA-256 with CRLF normalized to LF. Failed or infeasible starts are recorded as `null` and excluded from the minimum.

## Restart, sensitivity and convexity checks

```sh
python models/audit_report.py --output build/report-diagnostics.json
```

The [saved audit](../results/report_diagnostics.json) uses v3 and the pinned NumPy and SciPy versions. It reruns the 100 SLSQP starts, reoptimizes locally under the relaxed saturation limits, and tests the convexity inequality on fresh feasible timing pairs. The original restart and convexity logs are unavailable.

| Check | Report | Reproduction |
| --- | --- | --- |
| SLSQP best and worst | Best 114.2 veh-h/h, worst about 25% higher | Best 114.225, worst 142.928, a 25.1% spread |
| SLSQP restart counts | 15–16 distinct solutions and about 30% near the best | 95 feasible converged starts, 25 distinct delay scores rounded to 0.001, 16 of 95 within 0.001 of the best and 20 of 95 within 0.01 |
| Raise the saturation cap from 90% to 91% | About 0.19 veh-h/h attributed to Clayton southbound | 0.0000 for southbound alone, 0.1942 for both Clayton main-road directions, and 0.1942 corridor-wide |
| Convexity without platoons | 0 violations in 20,000 pairs | 0 violations |
| Convexity with an 80% platoon share | 5,975 violations in 20,000 pairs (29.88%) | 5,926 violations (29.63%) and a saved counterexample |

At Clayton, both main-road directions have the same flow-to-capacity ratio and use the same green. Both reach 90% saturation in the best plan. Relaxing the southbound constraint leaves the identical northbound constraint binding. The 0.1942 saving comes from reoptimizing when both constraints are relaxed. This check measures a finite change in the estimated delay, and the original multiplier calculation is unavailable.

The convexity audit draws two plans and one blend per pair with seed 42. It samples cycles uniformly over the feasible interval and samples each green uniformly within its feasible interval at that cycle. Both objectives use the same pairs and a tolerance of 10⁻⁹ veh-h/h. The Webster result describes these draws. The saved violating pair establishes nonconvexity for the platoon objective.

## How the models fit together

- [MAXBAND](linear_maxband.py) finds bands that fit within the green windows. A band can have zero width. To recover each green start, we add the accumulated travel time to the first band’s start and subtract the local time between the start of green and the band. The [tests](test_models.py) check both directions modulo the cycle.
- [The nonlinear objective](non_linear_webster.py) combines Webster delay with the waiting time of a platoon arriving from the next signal upstream. This comparison fixes the platoon share at 80% for the internal main-road approaches.
- [The simulation pipeline](../pipeline/src/formula.py) accounts for the County phase sequence and the share of upstream traffic that can reach the next light. It optimizes its own plans before evaluating them in SUMO.

The three scripts adapt [Noah Benschine’s implementation](https://github.com/NoahBenschine/5403_traffic_project/tree/f9219c86f1490c420e5ba6d7a05a11636d1d121f). The integration adds the corridor reader, intersection-specific lost times, the conversion from band position to signal offset, and solver feasibility checks.
