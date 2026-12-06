# mae-capacity: MAE link capacity analysis

Tells you when a link runs out of headroom and when to order more bandwidth.
The forecast's mean absolute error (MAE) is used as a safety buffer.

Run it on one link by entering the variables, or on every link in a topology
from a CSV. For each link you get a headroom ladder, the order date and a
trend graph.

## Run

```bash
python3 mae_analysis.py                              # enter variables at prompts
python3 mae_analysis.py link NAME CAP_G TARGET CURRENT MAE_G SLOPE_2WK_G [LEAD_WKS]
python3 mae_analysis.py topology LINKS.csv [--all]   # every link in a topology
python3 mae_analysis.py template TOPOLOGY.csv        # make LINKS.csv to fill in
```

From Python (CoderPad), with each variable named:

```python
from mae_analysis import mae_analysis, report, graph

r = mae_analysis(name="N1-N4", circuit_g=100, target_util=0.70, current_util=0.55, mae_g=3, slope_2wk_g=0.4, lead_time_wks=14)
report(r)
graph(r, "N1-N4.png")
```

Graphs are saved to `mae-output/` and need matplotlib. Without matplotlib you
still get the text analysis.

## Input variables

| Variable | Units | Example | What it is |
|---|---|---|---|
| `name` | text | `N1-N4` | Link name |
| `circuit_g` | Gbps | `100` | Circuit capacity |
| `target_util` | % or decimal | `70` or `0.70` | Highest utilization you plan to run at (default 70%) |
| `current_util` | % or decimal | `55` or `0.55` | Busy-hour P95 utilization today |
| `mae_g` | Gbps | `3` | Forecast MAE: how far off the trend usually is |
| `slope_2wk_g` | Gbps | `0.4` | Traffic growth every 2 weeks |
| `lead_time_wks` | weeks | `14` | Time to get a new circuit in service (default 13) |

## Output

### Headroom ladder

```
 100G  ┤ circuit capacity
  70G  ┤ target (70%)            ┐
  67G  ┤ trigger (target − MAE)  ┘ 3G MAE buffer
       │                         ┐
       │                         │ 12G headroom
  55G  ┤ current P95             ┘

Growth           : 0.4G every 2 weeks
Trigger in       : 60 wks (Jan 30, 2028)
Order by         : 46 wks (Oct 24, 2027)  (14-wk lead time)
Break-even growth: 1.71G every 2 weeks
STATUS           : OK - monitor
```

- **Capacity to target (30G):** margin kept on purpose for failover, bursts
  and events.
- **Target to trigger (3G):** the MAE buffer for forecast error.
- **Trigger to current (12G):** headroom, the growth the link can absorb
  before you act.

When a link is already past its trigger, the ladder shows by how much.

### Trend graph

![Growth to order and through lead time](images/order_leadtime.png)

- **Blue:** growth up to the order date, the last week to place the order.
- **Orange band:** the lead time. Load keeps growing while the circuit is built.
- **Trigger:** load reaches the trigger as the new circuit lands. Ordering any
  later means running past it.

## Topology links

1. Make a links file from a topology CSV with columns `a, z, links, bw`
   (for example [`2022-7-TE/backbone1.csv`](../2022-7-TE/backbone1.csv)):

   ```bash
   python3 mae_analysis.py template ../2022-7-TE/backbone1.csv
   ```

   This writes `backbone1_links.csv` with one row per link.

2. Fill in `current_util`, `mae_g` and `slope_2wk_g` for each link. Change
   `target_util` and `lead_time_wks` per link if needed. Capacity is
   `links × bw`, so parallel circuits are counted.

   ```
   a,z,links,bw,target_util,current_util,mae_g,slope_2wk_g,lead_time_wks
   A1,A2,1,100G,0.7,58,2.5,0.6,14
   ```

3. Run the analysis:

   ```bash
   python3 mae_analysis.py topology backbone1_links.csv
   ```

You get a summary of every link sorted by urgency, then a ladder and a graph
for each link that needs action. Add `--all` to include the links that are OK.

```
Link         Cap    Now   Trig   Room    Wks  Order  Status
A10-A13     100G  68.0G  67.5G  -0.5G      0    -14  OVER TRIGGER - reroute now + expedite
A8-A11      100G  66.0G  67.0G   1.0G      5     -9  LATE - expedite order + TE stopgap
A9-A12      100G  61.0G  68.0G   7.0G     12      2  ORDER NOW
A1-A4       100G  58.0G  68.0G  10.0G     25     15  OK - monitor
```

Example with made-up utilization values:
[`examples/backbone1_links.csv`](examples/backbone1_links.csv) and its
report, [`examples/backbone1_report.txt`](examples/backbone1_report.txt).

## The math

| Step | Formula |
|---|---|
| MAE | average of \|actual − forecast\| from backtesting the trend |
| Trigger | capacity × target utilization − MAE |
| Headroom | trigger − current P95 |
| Weeks to trigger | headroom ÷ weekly growth (growth per 2 weeks ÷ 2) |
| Order by | weeks to trigger − lead time |
| Break-even growth | headroom ÷ lead time × 2 (growth per 2 weeks at which the order is due today) |

| Status | Meaning |
|---|---|
| `OVER TRIGGER` | Load is at or past the trigger. Reroute now and expedite |
| `LATE` | Runway is shorter than the lead time. Expedite and use a TE stopgap |
| `ORDER NOW` | Order is due within 4 weeks |
| `OK - monitor` | Watch the 3-month trend for acceleration |

## How the 3- and 6-month trends fit

- **6-month trend** sets the steady growth slope. It drives circuit orders and budget.
- **3-month trend** catches recent acceleration. It drives expedites and TE reroutes.
- **MAE** sets how much to trust each trend. Backtest both per link and use
  the one with the lower MAE. If the two trends diverge by more than the MAE,
  growth has genuinely changed.

## Limits

- Linear growth only. Model known events, such as launches, migrations or
  large live events, as separate step increases. Folding them into the slope
  inflates both the slope and the MAE.
- MAE hides direction. Track signed error (bias) as well: a forecast that is
  consistently low leads to congestion even when the MAE looks small.
- MAE averages out large misses. On critical links, also check the worst
  miss or the RMSE.
