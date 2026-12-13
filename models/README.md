# Comparing coordination strategies

This experiment uses the same two-phase delay formula to score three timing strategies. The four lights run south from Forest Park Parkway to Clayton Road. Each green serves either Big Bend or the cross street. Lost time varies by intersection, the common cycle ranges from 60 to 150 seconds, and the maximum degree of saturation is 0.90.

| Strategy | Decision | Cycle (s) | Estimated delay (veh-h/h) |
| --- | --- | ---: | ---: |
| Zero offsets | Optimize cycle and green splits with all signals starting together | 128.20 | 151.54 |
| MAXBAND | Maximize the flow-weighted sum of the two directional bandwidths as fractions of the cycle, with proportional splits | 123.13 | 132.69 |
| Multistart SLSQP | Minimize corridor delay over cycle, splits and offsets | 126.30 | 120.41 |

These estimates come from the [saved comparison](../results/comparison.json) on the [v4 corridor export](../results/optimizer_input.json). They are separate from the held-out SUMO results. The available data and code do not establish the exact settings used to obtain the earlier fixed-share estimates in the report.

## Reproduce the comparison

After [installing the dependencies](../README.md#run-the-code), run these commands from the repository root.

```sh
python models/compare_models.py --starts 100 --seed 42 --output build/comparison.json
python models/compare_models.py --example
```

The first command uses the archived Big Bend inputs. After a pipeline rebuild, add `--input pipeline/build/optimizer_input.json` to use the new export. The second runs the original illustrative east–west example with a 70% platoon share and ten starts.

The [driver](compare_models.py) orders the Big Bend volumes and saturation flows as southbound, northbound, eastbound and westbound. It holds the initial cycle and green times fixed across starts and varies the last three starting offsets. The first light anchors the common clock. In the saved run, 97 of 100 SLSQP starts converged to feasible plans. The other entries are recorded as `null` and excluded from the minimum. Runtimes depend on the machine.

## How the models fit together

- [MAXBAND](linear_maxband.py) finds bands that fit within the green windows. A band can have zero width. To recover each green start, we add the accumulated travel time to the first band’s start and subtract the local time between the start of green and the band. The [tests](test_models.py) check both directions modulo the cycle.
- [The nonlinear objective](non_linear_webster.py) combines Webster delay with the waiting time of a platoon arriving from the next signal upstream. This comparison fixes the platoon share at 80% for the internal main-road approaches.
- [The simulation pipeline](../pipeline/src/formula.py) accounts for the County phase sequence and the share of upstream traffic that can reach the next light. It optimizes its own plans before evaluating them in SUMO.

The three scripts adapt [Noah Benschine’s implementation](https://github.com/NoahBenschine/5403_traffic_project/tree/f9219c86f1490c420e5ba6d7a05a11636d1d121f). The integration adds the corridor reader, intersection-specific lost times, the conversion from band position to signal offset, and solver feasibility checks.
