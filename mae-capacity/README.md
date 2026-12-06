# mae-capacity: MAE-buffered circuit capacity check

A small Python script that tells you when a circuit will run out of headroom
and when to order more bandwidth. It uses the forecast's mean absolute error
(MAE) as a safety buffer.


## The math

| Step | Formula |
|---|---|
| MAE | average of \|actual − forecast\| from backtesting the trend |
| Trigger | circuit × target utilization − MAE |
| Headroom | trigger − current load (P95) |
| Weeks to trigger | headroom ÷ weekly growth (growth per 2 weeks ÷ 2) |
| Order in | weeks to trigger − circuit lead time |
| Break-even slope | headroom ÷ lead time × 2 (growth per 2 weeks at which the order is due today) |

### Headroom

Headroom is the growth a link can absorb before you have to act: the gap
between today's load and the trigger, not the gap to 100%.

Example: 100G circuit, 70% target, 3G MAE, 55% current P95.

```
100G  ┤ circuit capacity
 70G  ┤ target (70%)            ┐
 67G  ┤ trigger (target − MAE)  ┘ 3G MAE buffer
      │                         ┐
      │                         │ 12G headroom
 55G  ┤ current P95             ┘
```

- **Capacity to target (30G):** margin kept on purpose for failover, bursts
  and events.
- **Target to trigger (3G):** the MAE buffer for forecast error.
- **Trigger to current (12G):** headroom. Divide it by weekly growth to get
  weeks to trigger, and compare that with the circuit lead time.

Status:

| Status | Meaning |
|---|---|
| `OVER TRIGGER` | Load is already past the trigger. Reroute now and expedite |
| `LATE` | Runway is shorter than the lead time. Expedite and use a TE stopgap |
| `ORDER NOW` | Order is due within 4 weeks |
| `OK - monitor` | Watch the 3-month trend for acceleration |

## How the 3- and 6-month trends fit

- **6-month trend** sets the steady growth slope. It drives circuit orders and budget.
- **3-month trend** catches recent acceleration. It drives expedites and TE reroutes.
- **MAE** sets how much to trust each trend. Backtest both per link and use
  the one with the lower MAE. If the two trends diverge by more than the MAE,
  growth has genuinely changed.

## Input variables

| # | Variable | Units | Example | What it is |
|---|---|---|---|---|
| 1 | `name` | text | `N1-N4` | Label for the link |
| 2 | `circuit_g` | Gbps | `100` | Circuit capacity |
| 3 | `target_util` | decimal | `0.75` | Highest utilization you plan to run at (75%) |
| 4 | `current_util` | decimal | `0.62` | Busy-hour P95 utilization today (62%) |
| 5 | `mae_g` | Gbps | `3` | Forecast MAE: how far off the trend usually is |
| 6 | `slope_2wk_g` | Gbps | `0.4` | Traffic growth every 2 weeks |
| 7 | `lead_time_wks` | weeks | `10` | Optional. Time to get a new circuit in service (default `13`) |

Utilization is a decimal (`0.75`), not a percent (`75`).

## Usage

Format to run the program in Python (CoderPad), with each variable named:

```python
from mae_capacity import mae_analysis, print_detail, print_trend_chart

r = mae_analysis(name="N1-N4", circuit_g=100, target_util=0.70, current_util=0.55, mae_g=3, slope_2wk_g=0.4, lead_time_wks=14)
print_detail(r, 100, 0.4)
print_trend_chart(r, 0.4)
```

Run one circuit from the command line, with the variables in the order above:

```bash
python3 mae_capacity.py NAME CIRCUIT_G TARGET_UTIL CURRENT_UTIL MAE_G SLOPE_2WK_G [LEAD_TIME_WKS]
python3 mae_capacity.py N1-N4 100 0.75 0.62 3 0.4 10
```

Run the four-circuit demo with no arguments:

```bash
python3 mae_capacity.py
```

Or from a Python one-liner:

```bash
python3 -c "from mae_capacity import *; r = mae_analysis('N1-N4', 100, 0.75, 0.62, 3, 0.4, lead_time_wks=10); print_detail(r, 100, 0.4); print_trend_chart(r, 0.4)"
```

To run several circuits, edit the `circuits` list at the bottom of the script:

```python
# name, circuit G, target util, current util, MAE G, slope G per 2 weeks
circuits = [
    ("N1-N4", 100, 0.75, 0.65, 3, 0.7),
]
```

One circuit, with a 10-week lead time:

```python
from mae_capacity import mae_analysis, print_detail, print_trend_chart
r = mae_analysis("Circuit", 100, 0.75, 0.62, 3, 0.4, lead_time_wks=10)
print_detail(r, 100, 0.4)
print_trend_chart(r, 0.4)
```

## Example: 100G, 75% target, 62% now, 3G MAE, +0.4G every 2 weeks, 10-week lead time

```
Current load     : 62.0 G
Trigger (w/ MAE) : 72.0 G
Headroom         : 10.0 G
Weeks to trigger : 50.0
Order in (weeks) : 40.0
Break-even slope : 2.00 G / 2wk
STATUS           : OK - monitor
```

Trend chart (`#` load, `T` MAE trigger, `X` target utilization), trimmed:

```
Trend: Circuit   # load   T trigger 72G   X target 75G
Week  57G                                            78G
   0  ############                        T      X         62.0G
  20  #####################               T      X         66.0G
  40  ###############################     T      X         70.0G <- ORDER BY
  50  ####################################T      X         72.0G <- TRIGGER
```

Full output: [`example_62pct.txt`](example_62pct.txt). Output from the
four-circuit demo, with a fleet summary sorted by urgency:
[`sample_output.txt`](sample_output.txt).

## Trend graph: growth to order and through lead time

100G circuit, 70% target, 55% now, 3G MAE, +0.4G every 2 weeks, 14-week lead time.

![Growth to order and through lead time](images/order_leadtime.png)

- **Blue:** growth from 55G to 64.2G at week 46, the last week to place the order.
- **Orange band:** the 14-week lead time. Load keeps growing while the circuit is built.
- **Trigger at week 60:** load reaches 67G as the new circuit lands, with no
  slack. Ordering any later means running past the trigger.

Make the graph for any circuit (needs matplotlib), with the same arguments as
`mae_capacity.py` plus an output file:

```bash
python3 plot_trend.py N1-N4 100 0.70 0.55 3 0.4 14 images/order_leadtime.png
```

## Limits

- Linear growth only. Model known events, such as launches, migrations or
  large live events, as separate step increases. Folding them into the slope
  inflates both the slope and the MAE.
- MAE hides direction. Track signed error (bias) as well: a forecast that is
  consistently low leads to congestion even when the MAE looks small.
- MAE averages out large misses. On critical links, also check the worst
  miss or the RMSE.
