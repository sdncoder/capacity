# mae-capacity: MAE link capacity analysis

Tells you when a link runs out of headroom and when to order more bandwidth.
The forecast's mean absolute error (MAE) is used as a safety buffer.

## Run  

````
mae_analysis(name, circuit_g, target_util, current_util, mae_g, slope_2wk_g, lead_time_wks)
````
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


## How the 3- and 6-month trends fit

- **6-month trend** sets the steady growth slope. It drives circuit orders and budget.
- **3-month trend** catches recent acceleration. It drives expedites and TE reroutes.
- **MAE** sets how much to trust each trend. Backtest both per link and use
  the one with the lower MAE. If the two trends diverge by more than the MAE,
  growth has genuinely changed.


