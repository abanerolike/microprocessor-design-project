# Extra studies for Project 2

These scripts ask how far the results of Project 2 hold. They run in Python and C only, and nothing here is on the FPGA. The Python scripts use the models in `../python` and do not change them.

## How to run

Install `../python/requirements.txt` first, then run everything in `results`, because the scripts read and write the tables in the current folder.

```
cd project_two/analysis/results
python ../p2_checks.py ../../python map
python ../p2_checks.py ../../python mapspec
python ../p2_more.py ../../python cut
python ../p2_more.py ../../python boundary
python ../draw_map.py
python ../p2_more.py ../../python ess
python ../p2_more.py ../../python multi
python ../p2_more.py ../../python pwmsens
python ../p2_projection.py ../../python
python ../p2_equilibrium.py ../../python
python ../p2_window.py ../../python
python ../p2_extra.py ../../python
gcc -O3 -o abc_si ../abc_si.c -lm
python ../p2_methods.py ./abc_si
python ../p2_robust.py ../../python eigen
python ../p2_robust.py ../../python gain
python ../p2_robust.py ../../python output
python ../p2_robust.py ../../python damping
python ../p2_robust.py ../../python governor
python ../p2_robust.py ../../python battery
python ../p2_robust.py ../../python events
python ../p2_charge.py ./abc_si
```

`mapspec` must run before `cut`, `p2_equilibrium.py` needs both, and `draw_map.py` needs `map`, `mapspec` and `boundary`.

## Tables

| File in `results` | Made by | Content |
|---|---|---|
| `check1_cut_spec.csv` | `p2_more.py cut` | `SAT` cut off the grid at six times after the limit is first reached |
| `check3_map.csv`, `check3_map_spec.csv` | `p2_checks.py map`, `mapspec` | `SAT` and `FB` at 30 points: power set point P0 0.5 to 1.0 pu, inverter share r 2 to 20 % |
| `check3_map.png` | `draw_map.py` | The two maps as a figure |
| `check4_boundary.csv` | `p2_more.py boundary` | Points near the edge of the map again in the integer model and the integer PWM model |
| `check5_ess.csv` | `p2_more.py ess` | Battery and DC link added, with charge and discharge limits and voltage trips |
| `check6_multi.csv` | `p2_more.py multi` | Two or four inverter groups with different set points or grid strength |
| `check7_pwm_sens.csv` | `p2_more.py pwmsens` | One edge point with other carrier phases and dead times |
| `check8_methods.csv` | `p2_methods.py` | `SAT`, `FB` and simple versions of three other ideas |
| `check9_filter_direction.csv` | `p2_methods.py` | Effect of one more filter, charging with a load loss, governor limit, short 2.0 pu allowance |
| `check10_projection.csv` | `p2_projection.py` | Excess current against power difference as the feedback signal, 90 runs |
| `check11_equilibrium.csv` | `p2_equilibrium.py` | Lowest grid frequency where `SAT` still has a steady operating point, compared with the 30 map points |
| `check12_boundary.csv` | `p2_equilibrium.py` | Points where the frequency goes below that value for a short time but `SAT` does not slip |
| `check13_window.csv` | `p2_window.py` | `SAT` and `FB` at the 30 points with both limits, up to 20 s and up to 60 s |
| `check14_no_trip.csv` | `p2_extra.py` | P0 1.0 pu with the limit change at 11 s, without and with the generator trip, 60 s |
| `check15_sat_recovery.csv` | `p2_extra.py` | The 31 `SAT` runs that slip: does the angle settle again within 60 s |
| `check16_eigen.csv` | `p2_robust.py eigen` | Least damped mode of `FB` at a steady point on the limit, for gains ks 0.03 to 1.0 |
| `check17_gain_time.csv` | `p2_robust.py gain` | Base case with eight gains: size of the angle ripple and load shedding |
| `check18_gain_points.csv` | `p2_robust.py gain` | `FB` with ks 0.2 and 0.3 at the 31 points that reach the limit, 60 s |
| `check19_output.csv` | `p2_robust.py output` | Steady output of `FB` at 1.0 pu, before the trip and at 59.004 Hz |
| `check20_damping.csv` | `p2_robust.py damping` | The 30 points again with load damping D 2, 1.5 and 1 |
| `check21_governor_cap.csv` | `p2_robust.py governor` | The 30 `spec` points with the governor output cut exactly at its limit |
| `check22_reserve.csv` | `p2_robust.py governor` | P0 1.0 pu with a governor reserve of 1 to 3.3 GW, 60 s |
| `check23_battery.csv` | `p2_robust.py battery` | Discharge limit 1.0 pu with two charge limits, 30 points |
| `check24_events.csv` | `p2_robust.py events` | Times of the first limit, power reversal, load shedding and a full turn |
| `check25_over_limit.csv` | `p2_robust.py events` | Short times over the limit after it changes to 1.0 pu, base case `FB` |
| `check26_charging.csv` | `p2_charge.py` | More charging cases: limit held at 1.2 pu, governor limited on the way down, limit change without a load loss |
| `check27_step.csv` | `p2_charge.py` | The C model with 10 and 8 us steps |

`p2_checks.py` also has `phases` and `spec`, which print the numbers of the base case.

## Settings and definitions

- Generator trip 3.3 GW on an 80 GVA grid, H 3.3 s, D 2, governor reserve 1 GW. "held" keeps the limit at 1.2 pu. "spec" changes it to 1.0 pu 10 s after the trip.
- `turns` is the whole number of full turns in the range of the angle between the inverter and the grid. We count a run with one turn or more as a loss of synchronism.
- `settled` in `check15` means that the angle moves less than 0.001 deg between 55 and 60 s and the limiter is off there. `settling time` is the last time the angle is 5 deg or more away from its final value.
- `time over limit` counts the time when the inverter current is more than 0.5 % over the limit. `limited [s]` in `check10` counts every 1 us step where the current reference is over the limit.
- `limiter acted` in `check10` is 1 when that time is not zero (52 of the 90 runs).

## Notes on the tables

- `abc_si.c` is written from the equations with three phase wires and SI units and shares no code with `../python`. At the 30 generator trip points (`spec`), the lowest frequency of `SAT` and `FB` differs from the Python model by less than 0.4 mHz. Both use the same assumptions, so this checks the equations and the code, not the assumptions.
- The other methods are our simple versions. They are not copies of any published controller.
- In `check8`, the power difference signal passes one more filter that `FB` does not have, so these rows are not a fair comparison of the two signals. The `match` rows in `check9` use the same filter setting for both.
- The value in `check11` is a sign of risk, not a proof. In `check12`, going less than 1 mHz below it for about 0.3 s did not cause a slip.
- All tables with time runs use 20 s, except `check13`, `check14`, `check15`, `check18` and `check22` (60 s) and `check25` (1 s after the change). In `check13`, the number of points with load shedding or slips is the same at 20 s and 60 s, with one exception: `FB` in `spec` sheds load at 1 point up to 20 s and at 2 points up to 60 s. Three `SAT` points in `spec` keep slipping after 20 s, so their turns depend on the length of the run. The model has no secondary frequency control.
- At P0 1.0 pu the inverter current is already a little over 1.0 pu, so in `check14` the limit change alone makes `SAT` slip at all five points. `FB` does not slip or shed load there without the trip.
- In `check15`, all 13 `held` runs and 16 of the 18 `spec` runs settle again, always after load shedding. The other two still slip at 60 s. The `held` points are also in `spec`, so the 31 runs are not 31 different points.
- `check9` has 259 rows. Seven are repeats, so there are 252 different settings.
- The 2.0 pu allowance in `check9` only raises the limit of the current reference for 140 ms. It is not a fault current test.
- A load loss is a negative generation loss in the model. Changes of voltage and load behavior are not modeled.
- In `check16`, a positive real part means that the oscillation grows. At 59.80 Hz and 1.2 pu this happens for ks 0.07 to 0.17 (slowly) and above 0.54, and at 59.40 Hz and 1.0 pu only above 0.52. We chose ks 0.2 before this check. Its damping ratio at the first point is only 0.005, so we ran ks 0.3 too (`check18`): no slip, and load shedding at the same two points. This is a check near one steady point, not a proof for large changes.
- Load damping matters for `FB`. In `check20`, `FB` sheds load at 0, 1 and 6 points (`held`) and 1, 7 and 13 points (`spec`) for D 2, 1.5 and 1. It does not slip in any of them.
- In `check22`, a reserve of 1.5 GW is enough for `FB` to shed no load at P0 1.0 pu.
- In `check23`, both methods trip at the same 19 points and at the same times, before the current limit is reached. So `FB` cannot help there, because the battery cannot give enough power.
- `grid power` in `check24` is in pu of the inverter group. A value below 0 means that the group takes power from the grid.
- The method numbers in `check26` and `check27` are 0 `SAT`, 1 `FB`, 3 power difference and 5 `FB` with the sign of the power. `FB` slips at every point where the limit is reached in `check26`, also when there is no load loss and only the limit changes.
- The battery and DC link values are our assumptions. In `check5`, `pole slips` stays at 0 in runs with a DC voltage trip, because the inverter leaves the grid first. This does not mean that it kept synchronism.
