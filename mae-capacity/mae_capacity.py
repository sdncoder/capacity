"""
MAE-buffered capacity check
Trigger  = circuit * target_util - MAE
Headroom = trigger - current load
Weeks to trigger = headroom / weekly growth
Order by = weeks to trigger - lead time
"""

LEAD_TIME_WEEKS = 13  # ~3 months to land a new circuit


def mae_analysis(name, circuit_g, target_util, current_util, mae_g, slope_2wk_g,
                 lead_time_wks=LEAD_TIME_WEEKS):
    current_g = circuit_g * current_util
    trigger_g = circuit_g * target_util - mae_g
    headroom_g = trigger_g - current_g
    slope_wk = slope_2wk_g / 2

    if slope_wk <= 0:
        wks_to_trigger = float("inf")
    else:
        wks_to_trigger = max(headroom_g, 0) / slope_wk

    order_in_wks = wks_to_trigger - lead_time_wks
    breakeven_2wk = (headroom_g / lead_time_wks) * 2  # slope where order is due today

    if headroom_g <= 0:
        status = "OVER TRIGGER - reroute now + expedite"
    elif order_in_wks <= 0:
        status = "LATE - expedite order + TE stopgap"
    elif order_in_wks <= 4:
        status = "ORDER NOW"
    else:
        status = "OK - monitor"

    return {
        "name": name,
        "target_g": circuit_g * target_util,
        "lead_time_wks": lead_time_wks,
        "current_g": current_g,
        "trigger_g": trigger_g,
        "headroom_g": headroom_g,
        "wks_to_trigger": wks_to_trigger,
        "order_in_wks": order_in_wks,
        "breakeven_2wk": breakeven_2wk,
        "status": status,
    }


def print_detail(r, circuit_g, slope_2wk_g, weeks=24):
    print(f"\n=== {r['name']} ===")
    print(f"Current load     : {r['current_g']:.1f} G")
    print(f"Trigger (w/ MAE) : {r['trigger_g']:.1f} G")
    print(f"Headroom         : {r['headroom_g']:.1f} G")
    print(f"Weeks to trigger : {r['wks_to_trigger']:.1f}")
    print(f"Order in (weeks) : {r['order_in_wks']:.1f}")
    print(f"Break-even slope : {r['breakeven_2wk']:.2f} G / 2wk")
    print(f"STATUS           : {r['status']}")

    print("\nWeek  Load(G)  Util   Flag")
    for wk in range(0, weeks + 1, 2):
        load = r["current_g"] + slope_2wk_g * wk / 2
        flag = "<-- TRIGGER" if load >= r["trigger_g"] else ""
        print(f"{wk:>4}  {load:>7.1f}  {load / circuit_g:>5.0%}  {flag}")


def print_trend_chart(r, slope_2wk_g, weeks=None, width=50):
    """ASCII trend chart: # = load, T = MAE trigger, X = target util."""
    if weeks is None:
        weeks = int(min(max(r["wks_to_trigger"] + 6, 12), 104))
    lo = int(r["current_g"]) - 5
    hi = int(r["target_g"]) + 3
    scale = width / (hi - lo)

    def col(g):
        return int(round((g - lo) * scale))

    t_col, x_col = col(r["trigger_g"]), col(r["target_g"])
    order_wk = r["order_in_wks"]

    print(f"\nTrend: {r['name']}   # load   T trigger {r['trigger_g']:.0f}G   "
          f"X target {r['target_g']:.0f}G")
    print(f"Week  {lo}G{' ' * (width - len(str(lo)) - len(str(hi)) - 2)}{hi}G")
    for wk in range(0, weeks + 1, 2):
        load = r["current_g"] + slope_2wk_g * wk / 2
        row = ["#" if i < col(load) else " " for i in range(width + 1)]
        row[t_col] = "T"
        row[x_col] = "X"
        note = ""
        if order_wk >= 0 and wk <= order_wk < wk + 2:
            note = " <- ORDER BY"
        if load >= r["trigger_g"] and load - slope_2wk_g < r["trigger_g"]:
            note = " <- TRIGGER"
        print(f"{wk:>4}  {''.join(row)} {load:5.1f}G{note}")


def print_summary(results):
    print("\nCircuit     Now(G)  Trig(G)  Wks->Trig  Order-in  Status")
    for r in sorted(results, key=lambda x: x["order_in_wks"]):
        print(f"{r['name']:<10} {r['current_g']:>6.1f}  {r['trigger_g']:>7.1f}  "
              f"{r['wks_to_trigger']:>9.1f}  {r['order_in_wks']:>8.1f}  {r['status']}")


USAGE = """usage: python3 mae_capacity.py NAME CIRCUIT_G TARGET_UTIL CURRENT_UTIL MAE_G SLOPE_2WK_G [LEAD_TIME_WKS]
example: python3 mae_capacity.py N1-N4 100 0.75 0.62 3 0.4 10
no arguments: runs the four-circuit demo"""


def run_from_args(args):
    if len(args) not in (6, 7):
        print(USAGE)
        sys.exit(1)
    name = args[0]
    circuit_g, target_util, current_util, mae_g, slope_2wk_g = map(float, args[1:6])
    lead = float(args[6]) if len(args) == 7 else LEAD_TIME_WEEKS
    r = mae_analysis(name, circuit_g, target_util, current_util, mae_g,
                     slope_2wk_g, lead_time_wks=lead)
    print_detail(r, circuit_g, slope_2wk_g)
    print_trend_chart(r, slope_2wk_g)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        if sys.argv[1] in ("-h", "--help"):
            print(USAGE)
            sys.exit(0)
        run_from_args(sys.argv[1:])
        sys.exit(0)

    # name, circuit G, target util, current util, MAE G, slope G per 2 weeks
    circuits = [
        ("N1-N4",   100, 0.75, 0.65, 3, 0.7),
        ("N4-N16",  100, 0.75, 0.55, 3, 0.5),
        ("N16-N20", 100, 0.75, 0.68, 4, 1.2),
        ("N1-N20",  100, 0.75, 0.40, 2, 0.2),
    ]

    results = [mae_analysis(*c) for c in circuits]

    # Detail + trend chart on the first circuit, then fleet summary by urgency
    print_detail(results[0], circuits[0][1], circuits[0][5])
    print_trend_chart(results[0], circuits[0][5])
    print_summary(results)
