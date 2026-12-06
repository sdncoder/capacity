"""
Plot growth up to the order date and through the circuit lead time.

usage: python3 plot_trend.py NAME CIRCUIT_G TARGET_UTIL CURRENT_UTIL MAE_G SLOPE_2WK_G [LEAD_TIME_WKS] [OUT.png]
example: python3 plot_trend.py N1-N4 100 0.70 0.55 3 0.4 14 images/order_leadtime.png
Needs matplotlib.
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from mae_capacity import mae_analysis, LEAD_TIME_WEEKS


def plot_trend(r, slope_2wk_g, out="trend.png"):
    slope_wk = slope_2wk_g / 2
    trig_wk = round(r["wks_to_trigger"], 6)
    order_wk = round(r["order_in_wks"], 6)
    end_wk = trig_wk + 4

    def load(w):
        return r["current_g"] + slope_wk * w

    fig, ax = plt.subplots(figsize=(9, 5), dpi=120)

    if order_wk > 0:
        ax.plot([0, order_wk], [load(0), load(order_wk)], color="#257de0", lw=2,
                label=f"Growth to order (wk 0–{order_wk:.0f})")
        ax.axvspan(order_wk, trig_wk, color="#f47230", alpha=0.10)
        ax.plot([order_wk, end_wk], [load(order_wk), load(end_wk)], color="#f47230",
                lw=2, ls="--", label=f"Growth during lead time (wk {order_wk:.0f}–{trig_wk:.0f})")
        ax.axvline(order_wk, color="#888780", ls=":", lw=1)
        ax.annotate(f"Order wk {order_wk:.0f}\n{load(order_wk):.1f}G",
                    (order_wk, load(order_wk)), xytext=(-10, -48),
                    textcoords="offset points", fontsize=9)
        ax.text((order_wk + trig_wk) / 2, r["current_g"] - 3,
                f"{r['lead_time_wks']:.0f}-wk lead time", ha="center", fontsize=9, color="#666666")
    else:
        ax.plot([0, end_wk], [load(0), load(end_wk)], color="#f47230", lw=2, ls="--",
                label="Growth (order is late)")

    ax.axhline(r["trigger_g"], color="#ec4647", ls="--", lw=1.5,
               label=f"Trigger {r['trigger_g']:.0f}G (target − MAE)")
    ax.axhline(r["target_g"], color="#888780", ls=":", lw=1.5,
               label=f"Target {r['target_g']:.0f}G")
    ax.axvline(trig_wk, color="#888780", ls=":", lw=1)
    ax.plot([0, order_wk if order_wk > 0 else 0, trig_wk],
            [load(0), load(max(order_wk, 0)), r["trigger_g"]], "o",
            color="#257de0", ms=6, zorder=5)
    ax.annotate(f"Trigger wk {trig_wk:.0f}", (trig_wk, r["trigger_g"]),
                xytext=(6, -16), textcoords="offset points", fontsize=9)

    ax.set_xlim(0, end_wk)
    ax.set_ylim(r["current_g"] - 5, r["target_g"] + 2)
    ax.set_xlabel("Weeks from today")
    ax.set_ylabel("Gbps (P95)")
    ax.set_title(f"{r['name']}: growth to order and through lead time", fontsize=11)
    ax.grid(axis="y", color="#e7e7e7")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(out)
    print(f"saved {out}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) not in (6, 7, 8):
        print(__doc__)
        sys.exit(1)
    c, t, u, m, s = map(float, a[1:6])
    lead = float(a[6]) if len(a) >= 7 else LEAD_TIME_WEEKS
    out = a[7] if len(a) == 8 else "trend.png"
    r = mae_analysis(a[0], c, t, u, m, s, lead_time_wks=lead)
    plot_trend(r, s, out)
