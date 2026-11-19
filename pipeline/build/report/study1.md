# Study 1 · Formula versus simulator search

Training Spearman correlation across 30 random feasible plans was 0.77. The simulator search used 120 objective calls, including 3 infeasible calls, and 234 SUMO launches in 962.6 seconds.

Mean paired saving for simulator search was +1.54 veh-h/h (+1.05%). The 95% paired interval was [-0.21, +3.29] veh-h/h.

| route seed | driving seed | formula delay | search delay | paired saving |
|---|---|---|---|---|
| 2042 | 2001 | 144.2 | 143.3 | +0.84 |
| 2043 | 2002 | 164.8 | 157.9 | +6.91 |
| 2044 | 2003 | 147.2 | 145.5 | +1.75 |
| 2045 | 2004 | 157.5 | 154.0 | +3.48 |
| 2046 | 2005 | 140.8 | 139.5 | +1.37 |
| 2047 | 2006 | 141.8 | 140.0 | +1.81 |
| 2048 | 2007 | 144.4 | 144.2 | +0.22 |
| 2049 | 2008 | 142.3 | 144.6 | -2.31 |
| 2050 | 2009 | 142.2 | 140.5 | +1.74 |
| 2051 | 2010 | 139.6 | 140.0 | -0.42 |

## Timing decisions

Positive savings mean less SUMO delay for the comparison plan. The first four comparisons fix the cycle. The final comparison lets the formula retune the cycle, splits and offsets together. Each interval covers one paired comparison.

| reference plan | comparison plan | mean saving (veh-h/h) | 95% paired interval |
|---|---|---|---|
| Webster, shared cycle | Formula, splits only | -1.76 | [-5.11, +1.60] |
| Webster, shared cycle | Formula, offsets only | +31.94 | [+28.79, +35.09] |
| Formula, offsets only | Formula, splits and offsets | -2.57 | [-4.38, -0.76] |
| Formula, splits only | Formula, splits and offsets | +31.12 | [+28.21, +34.04] |
| Formula, splits and offsets | Formula stand-in, variable cycle | +17.00 | [+14.71, +19.29] |
