# 2022-7 TE-LSP plan — Backbone1

A traffic-engineering LSP design for ST 2022-7 video between every pair of
Backbone1 POPs: **78 flows, 156 LSPs** (an A and a B LSP per flow).
`lsp_plan.py` builds it, checks it against every normal, single and double
link failure, and writes the tables, report and maps in this folder.

## Design rules

| Item | Setting |
|---|---|
| LSPs per flow | 2: `V27-<head>-<tail>-A` and `-B`, both carrying the full video flow |
| A/B diversity | Primary paths share **no link and no transit POP** from source to destination |
| Metro shared risk | Transit POPs within 25 km count as one site (A8/A11, A10/A13, A3/A4), so A and B never both rely on the same metro |
| Skew | A/B delay difference within **10 ms** on the primaries (set to your receivers' buffer) |
| Path selection | Strict explicit route (ERO) per LSP, as in the tables below |
| Standby (34 flows) | Pre-signalled secondary path C, shared by A and B: no link in common with A or B and within the skew budget of both |
| Dynamic reroute (44 flows) | No standby fits the skew budget, so a failed LSP re-signals by CSPF on the shortest path that **excludes the other leg's links** |
| Fast reroute | Link-protect bypass on every LSP, to cover the gap until the head-end moves the LSP |
| Bandwidth | **2.38 G** reserved per LSP (the design limit, see below) |
| Priority | Setup/hold 0/0, so video LSPs are never preempted |

## Result

| Plan | Max video per LSP | Video total | Carried (A + B) | Binding case |
|---|---:|---:|---:|---|
| Original (lowest latency, shortest-path reroute, no standby) | 1.75 G | 137 G | 274 G | A6–A3 with A5–A4 + A7–A2 down |
| New rules, lowest-latency paths | 2.17 G | 170 G | 339 G | |
| **New plan, load-optimized** | **2.38 G** | **186 G** | **371 G** | A3–A6 with A5–A7 + A10–A13 down, and A7–A9 with A3–A6 + A4–A10 down |

At 2.38 G per LSP no 100G link saturates under any double link failure, a
**36% gain** over the original plan. Reserved bandwidth (primaries plus the
shared standby) peaks at 79 G on A6–A3, so every LSP and standby can be
signalled with its full bandwidth.

![Worst load per link under any double failure](plan_worst_per_link.png)

## Optimization summary

1. **Diversity tightened.** A and B now avoid each other's links, transit POPs
   and metro sites end to end. The original plan avoided shared links and
   POPs but could put A through A8 and B through A11, on the same campus.
2. **Load spread off A6–A3.** For each flow the optimizer kept the diverse
   A/B pairs within the skew budget whose slower path is no more than 3 ms
   behind the fastest option, then searched across all flows to minimize the
   worst link load over all 301 failure cases. 25 of 78 flows moved off their
   lowest-latency pair. Worst-case load is now spread across A3–A6, A7–A9,
   A4–A10, A4–A5 and A5–A6 instead of piling onto A3–A6.
3. **Reroutes stay diverse.** A failed LSP moves to its standby or to a path
   that avoids the other leg, so after the first failure A and B are still
   apart. With failures that happen one after another (time to re-signal in
   between), no double failure takes out both legs.
4. **Faster recovery.** In the original plan every both-legs hit waited for a
   CSPF re-signal (518 flow events across 174 double failures). Now 282 of
   550 flow events switch to a pre-signalled standby, and 268 wait for a
   re-signal.

## Risks

| Risk | Detail | Mitigation |
|---|---|---|
| Simultaneous double failure | If one link on A and one on B fail at the same moment, both legs drop. This hits some flow in 197 of 276 double failures, slightly more than the original 174 because diverse paths are longer. | Map real shared-risk groups (conduits, carriers, buildings) so the most likely double failures can't hit A and B. Give critical flows a third live copy. |
| Skew after a single failure | 44 flows have no standby within 10 ms. Their diverse reroute can run long: 118 single-failure cases across 40 flows go over 10 ms, worst 33.3 ms (A10–A13 with A8–A10 down). Until the leg is repaired, the receiver can't merge A and B and the flow runs unprotected. | Size receiver buffers for the worst reroute skew, or allow a non-diverse reroute for metro-adjacent pairs (A10–A13, A11–A8, A3–A4, A11–A10, A8–A10). |
| A2–A1 | No diverse pair fits 10 ms; the best is 18.0 / 32.6 ms (14.6 ms skew). | Larger receiver buffer for this flow, or a new route between A2 and A1. |
| Capacity headroom | At 2.38 G per LSP, A6–A3 and A9–A7 reach 100% in their worst double failures. Any growth beyond 2.38 G per flow, or unequal flow sizes, breaks the double-failure guarantee. | Use 2.38 G as the admission limit. Re-run with a real demand matrix. Add capacity on A6–A3 and A9–A7 first. |
| Standby shares a POP | 11 flows' standby path transits a POP that A or B also uses (no fully POP-diverse standby exists within skew). | A failure of that POP can hit two of the three paths. |
| End POPs | A and B start and end on the same head-end and tail-end POPs. A POP failure takes the flow down regardless of the LSP design. | Dual-home sources and receivers to two POPs where it matters. |
| Model assumptions | One equal flow per POP pair; latency is a propagation estimate; all links 100G. | Re-run `lsp_plan.py` with measured latency and real flow sizes before configuring. |

## LSP table

One row per flow. A is the faster primary; B is the diverse primary; C is the
shared standby (blank = dynamic diverse reroute). ⚠ marks a flow over the
10 ms skew budget. "Re-pathed" marks flows the optimizer moved off the
lowest-latency pair. Per-LSP configuration (156 rows, with bandwidth,
priority, FRR and diversity constraint) is in [`lsp_plan.csv`](lsp_plan.csv).

| # | Flow | Path A (primary) | A ms | Path B (primary) | B ms | Skew ms | Standby C | C ms | Re-pathed |
|---:|---|---|---:|---|---:|---:|---|---:|:---:|
| 1 | A1–A2 | A1 - A2 | 3.13 | A1 - A3 - A2 | 18.01 | 14.87 ⚠ | dynamic, diverse from other leg |  |  |
| 2 | A1–A3 | A1 - A3 | 9.50 | A1 - A2 - A3 | 11.64 | 2.14 | A1 - A4 - A3 | 9.69 | ✓ |
| 3 | A1–A4 | A1 - A4 | 9.56 | A1 - A3 - A4 | 9.63 | 0.07 | dynamic, diverse from other leg |  |  |
| 4 | A1–A5 | A1 - A4 - A5 | 16.22 | A1 - A2 - A7 - A5 | 19.49 | 3.27 | dynamic, diverse from other leg |  |  |
| 5 | A1–A6 | A1 - A3 - A6 | 18.91 | A1 - A2 - A7 - A5 - A6 | 27.74 | 8.83 | dynamic, diverse from other leg |  |  |
| 6 | A1–A7 | A1 - A2 - A7 | 17.19 | A1 - A4 - A5 - A7 | 18.53 | 1.34 | dynamic, diverse from other leg |  |  |
| 7 | A1–A8 | A1 - A4 - A10 - A8 | 28.27 | A1 - A2 - A7 - A9 - A8 | 29.81 | 1.54 | A1 - A3 - A6 - A11 - A8 | 24.74 | ✓ |
| 8 | A1–A9 | A1 - A2 - A7 - A9 | 24.37 | A1 - A3 - A6 - A9 | 24.95 | 0.57 | A1 - A4 - A10 - A8 - A9 | 33.70 |  |
| 9 | A1–A10 | A1 - A4 - A5 - A6 - A13 - A10 | 31.80 | A1 - A2 - A7 - A9 - A8 - A10 | 31.97 | 0.17 | A1 - A3 - A4 - A10 | 26.18 | ✓ |
| 10 | A1–A11 | A1 - A3 - A4 - A10 - A8 - A11 | 28.36 | A1 - A2 - A7 - A9 - A11 | 29.81 | 1.45 | A1 - A4 - A5 - A6 - A11 | 30.29 | ✓ |
| 11 | A1–A12 | A1 - A2 - A7 - A12 | 27.10 | A1 - A3 - A6 - A9 - A12 | 31.16 | 4.06 | dynamic, diverse from other leg |  |  |
| 12 | A1–A13 | A1 - A4 - A10 - A13 | 26.18 | A1 - A2 - A7 - A9 - A8 - A13 | 32.04 | 5.86 | A1 - A3 - A6 - A13 | 26.16 | ✓ |
| 13 | A2–A3 | A2 - A3 | 8.51 | A2 - A1 - A3 | 12.63 | 4.12 | dynamic, diverse from other leg |  |  |
| 14 | A2–A4 | A2 - A3 - A4 | 8.64 | A2 - A1 - A4 | 12.69 | 4.05 | dynamic, diverse from other leg |  |  |
| 15 | A2–A5 | A2 - A7 - A5 | 16.36 | A2 - A1 - A4 - A5 | 19.35 | 3.00 | A2 - A3 - A6 - A5 | 26.17 | ✓ |
| 16 | A2–A6 | A2 - A3 - A6 | 17.92 | A2 - A7 - A5 - A6 | 24.61 | 6.69 | dynamic, diverse from other leg |  |  |
| 17 | A2–A7 | A2 - A7 | 14.05 | A2 - A3 - A4 - A5 - A7 | 17.61 | 3.56 | dynamic, diverse from other leg |  |  |
| 18 | A2–A8 | A2 - A7 - A9 - A8 | 26.67 | A2 - A3 - A4 - A10 - A8 | 27.35 | 0.68 | A2 - A1 - A3 - A6 - A11 - A8 | 27.88 | ✓ |
| 19 | A2–A9 | A2 - A7 - A9 | 21.24 | A2 - A3 - A6 - A9 | 23.96 | 2.71 | dynamic, diverse from other leg |  |  |
| 20 | A3–A4 | A3 - A1 - A4 | 19.05 | A3 - A6 - A5 - A4 | 24.33 | 5.27 | dynamic, diverse from other leg |  |  |
| 21 | A3–A5 | A3 - A6 - A5 | 17.66 | A3 - A1 - A4 - A5 | 25.72 | 8.06 | A3 - A2 - A7 - A5 | 24.87 | ✓ |
| 22 | A3–A6 | A3 - A6 | 9.41 | A3 - A4 - A5 - A6 | 15.05 | 5.63 | dynamic, diverse from other leg |  |  |
| 23 | A3–A7 | A3 - A2 - A7 | 22.56 | A3 - A6 - A9 - A7 | 22.64 | 0.07 | A3 - A1 - A4 - A5 - A7 | 28.03 | ✓ |
| 24 | A3–A8 | A3 - A4 - A10 - A8 | 18.85 | A3 - A6 - A9 - A8 | 20.88 | 2.04 | dynamic, diverse from other leg |  | ✓ |
| 25 | A3–A9 | A3 - A6 - A9 | 15.45 | A3 - A4 - A5 - A7 - A9 | 16.29 | 0.84 | dynamic, diverse from other leg |  |  |
| 26 | A4–A5 | A4 - A1 - A2 - A7 - A5 | 29.05 | A4 - A10 - A13 - A6 - A5 | 32.13 | 3.08 | dynamic, diverse from other leg |  | ✓ |
| 27 | A4–A6 | A4 - A3 - A6 | 9.54 | A4 - A5 - A6 | 14.92 | 5.37 | dynamic, diverse from other leg |  |  |
| 28 | A4–A7 | A4 - A1 - A2 - A7 | 26.74 | A4 - A3 - A6 - A11 - A9 - A7 | 27.98 | 1.24 | A4 - A10 - A13 - A6 - A5 - A7 | 34.43 | ✓ |
| 29 | A4–A8 | A4 - A10 - A8 | 18.71 | A4 - A5 - A6 - A11 - A8 | 20.75 | 2.03 | A4 - A3 - A6 - A13 - A8 | 19.03 | ✓ |
| 30 | A4–A9 | A4 - A3 - A6 - A9 | 15.58 | A4 - A5 - A7 - A9 | 16.16 | 0.58 | A4 - A10 - A8 - A9 | 24.15 |  |
| 31 | A5–A6 | A5 - A6 | 8.25 | A5 - A7 - A9 - A6 | 15.53 | 7.28 | A5 - A4 - A3 - A6 | 16.21 |  |
| 32 | A5–A7 | A5 - A6 - A9 - A7 | 21.47 | A5 - A4 - A3 - A2 - A7 | 29.36 | 7.89 | dynamic, diverse from other leg |  |  |
| 33 | A5–A8 | A5 - A7 - A9 - A8 | 14.92 | A5 - A6 - A13 - A8 | 17.74 | 2.81 | A5 - A4 - A3 - A6 - A11 - A8 | 22.04 | ✓ |
| 34 | A5–A9 | A5 - A7 - A9 | 9.49 | A5 - A6 - A9 | 14.28 | 4.79 | dynamic, diverse from other leg |  |  |
| 35 | A6–A7 | A6 - A5 - A7 | 10.55 | A6 - A9 - A7 | 13.22 | 2.67 | dynamic, diverse from other leg |  |  |
| 36 | A6–A8 | A6 - A13 - A8 | 9.49 | A6 - A9 - A8 | 11.47 | 1.98 | A6 - A11 - A8 | 5.83 | ✓ |
| 37 | A6–A9 | A6 - A9 | 6.04 | A6 - A11 - A9 | 11.25 | 5.22 | A6 - A13 - A10 - A8 - A9 | 14.92 |  |
| 38 | A7–A8 | A7 - A9 - A8 | 12.62 | A7 - A5 - A6 - A11 - A8 | 16.39 | 3.77 | dynamic, diverse from other leg |  |  |
| 39 | A7–A9 | A7 - A9 | 7.19 | A7 - A12 - A9 | 16.13 | 8.95 | A7 - A5 - A6 - A9 | 16.59 |  |
| 40 | A8–A9 | A8 - A9 | 5.43 | A8 - A11 - A9 | 5.45 | 0.01 | dynamic, diverse from other leg |  |  |
| 41 | A10–A2 | A10 - A4 - A3 - A2 | 25.19 | A10 - A8 - A9 - A7 - A2 | 28.84 | 3.64 | A10 - A13 - A6 - A3 - A1 - A2 | 29.37 |  |
| 42 | A10–A3 | A10 - A4 - A3 | 16.68 | A10 - A13 - A6 - A3 | 16.74 | 0.05 | dynamic, diverse from other leg |  |  |
| 43 | A10–A4 | A10 - A4 | 16.55 | A10 - A13 - A6 - A3 - A4 | 16.87 | 0.32 | A10 - A8 - A9 - A7 - A5 - A4 | 23.75 |  |
| 44 | A10–A5 | A10 - A13 - A6 - A5 | 15.57 | A10 - A8 - A9 - A7 - A5 | 17.09 | 1.51 | A10 - A4 - A5 | 23.22 |  |
| 45 | A10–A6 | A10 - A13 - A6 | 7.32 | A10 - A8 - A11 - A6 | 7.99 | 0.67 | dynamic, diverse from other leg |  |  |
| 46 | A10–A7 | A10 - A8 - A9 - A7 | 14.78 | A10 - A13 - A6 - A5 - A7 | 17.88 | 3.10 | dynamic, diverse from other leg |  |  |
| 47 | A10–A8 | A10 - A8 | 2.16 | A10 - A13 - A8 | 2.31 | 0.15 | dynamic, diverse from other leg |  |  |
| 48 | A10–A9 | A10 - A8 - A9 | 7.59 | A10 - A13 - A6 - A9 | 13.36 | 5.77 | dynamic, diverse from other leg |  |  |
| 49 | A10–A11 | A10 - A8 - A9 - A11 | 13.03 | A10 - A13 - A6 - A11 | 13.14 | 0.12 | dynamic, diverse from other leg |  |  |
| 50 | A10–A12 | A10 - A8 - A11 - A12 | 11.72 | A10 - A13 - A6 - A9 - A12 | 19.58 | 7.86 | dynamic, diverse from other leg |  |  |
| 51 | A10–A13 | A10 - A13 | 0.07 | A10 - A8 - A13 | 4.40 | 4.32 | dynamic, diverse from other leg |  |  |
| 52 | A11–A2 | A11 - A6 - A3 - A2 | 23.74 | A11 - A9 - A7 - A2 | 26.67 | 2.94 | A11 - A8 - A10 - A4 - A1 - A2 | 31.41 |  |
| 53 | A11–A3 | A11 - A6 - A3 | 15.23 | A11 - A8 - A10 - A4 - A3 | 18.86 | 3.63 | dynamic, diverse from other leg |  |  |
| 54 | A11–A4 | A11 - A8 - A13 - A10 - A4 | 18.87 | A11 - A6 - A5 - A4 | 20.73 | 1.86 | A11 - A9 - A6 - A3 - A4 | 21.01 | ✓ |
| 55 | A11–A5 | A11 - A6 - A5 | 14.07 | A11 - A9 - A7 - A5 | 14.92 | 0.86 | dynamic, diverse from other leg |  |  |
| 56 | A11–A6 | A11 - A6 | 5.82 | A11 - A9 - A6 | 11.47 | 5.65 | A11 - A8 - A10 - A13 - A6 | 9.50 | ✓ |
| 57 | A11–A7 | A11 - A9 - A7 | 12.62 | A11 - A6 - A5 - A7 | 16.37 | 3.75 | A11 - A12 - A7 | 19.46 |  |
| 58 | A11–A8 | A11 - A9 - A8 | 10.87 | A11 - A6 - A13 - A8 | 15.30 | 4.44 | dynamic, diverse from other leg |  | ✓ |
| 59 | A11–A9 | A11 - A9 | 5.43 | A11 - A8 - A9 | 5.45 | 0.01 | A11 - A6 - A9 | 11.85 |  |
| 60 | A11–A12 | A11 - A12 | 9.54 | A11 - A9 - A12 | 11.65 | 2.10 | dynamic, diverse from other leg |  |  |
| 61 | A11–A13 | A11 - A6 - A13 | 13.07 | A11 - A9 - A8 - A13 | 13.10 | 0.03 | dynamic, diverse from other leg |  | ✓ |
| 62 | A12–A2 | A12 - A7 - A2 | 23.97 | A12 - A9 - A6 - A3 - A2 | 30.17 | 6.20 | dynamic, diverse from other leg |  |  |
| 63 | A12–A3 | A12 - A7 - A5 - A4 - A3 | 19.02 | A12 - A9 - A6 - A3 | 21.67 | 2.65 | dynamic, diverse from other leg |  |  |
| 64 | A12–A4 | A12 - A7 - A5 - A4 | 18.89 | A12 - A9 - A6 - A3 - A4 | 21.80 | 2.91 | A12 - A11 - A8 - A10 - A4 | 28.27 |  |
| 65 | A12–A5 | A12 - A7 - A5 | 12.22 | A12 - A9 - A6 - A5 | 20.50 | 8.28 | dynamic, diverse from other leg |  |  |
| 66 | A12–A6 | A12 - A9 - A6 | 12.25 | A12 - A11 - A6 | 15.36 | 3.11 | A12 - A7 - A5 - A6 | 20.47 |  |
| 67 | A12–A7 | A12 - A7 | 9.92 | A12 - A9 - A7 | 13.40 | 3.49 | dynamic, diverse from other leg |  |  |
| 68 | A12–A8 | A12 - A11 - A8 | 9.56 | A12 - A9 - A8 | 11.65 | 2.09 | dynamic, diverse from other leg |  |  |
| 69 | A12–A9 | A12 - A9 | 6.22 | A12 - A11 - A9 | 14.98 | 8.76 | dynamic, diverse from other leg |  |  |
| 70 | A12–A13 | A12 - A11 - A8 - A13 | 11.79 | A12 - A9 - A6 - A13 | 19.50 | 7.71 | dynamic, diverse from other leg |  | ✓ |
| 71 | A13–A2 | A13 - A6 - A3 - A2 | 25.17 | A13 - A8 - A9 - A7 - A2 | 28.91 | 3.74 | A13 - A10 - A4 - A1 - A2 | 29.31 | ✓ |
| 72 | A13–A3 | A13 - A6 - A3 | 16.67 | A13 - A10 - A4 - A3 | 16.76 | 0.09 | dynamic, diverse from other leg |  |  |
| 73 | A13–A4 | A13 - A10 - A4 | 16.63 | A13 - A6 - A3 - A4 | 16.80 | 0.17 | A13 - A8 - A9 - A7 - A5 - A4 | 23.83 |  |
| 74 | A13–A5 | A13 - A6 - A5 | 15.50 | A13 - A8 - A9 - A7 - A5 | 17.16 | 1.66 | A13 - A10 - A4 - A5 | 23.29 | ✓ |
| 75 | A13–A6 | A13 - A6 | 7.25 | A13 - A8 - A11 - A6 | 8.07 | 0.81 | A13 - A10 - A8 - A9 - A6 | 13.70 | ✓ |
| 76 | A13–A7 | A13 - A8 - A9 - A7 | 14.85 | A13 - A6 - A5 - A7 | 17.81 | 2.95 | A13 - A10 - A8 - A11 - A12 - A7 | 21.71 | ✓ |
| 77 | A13–A8 | A13 - A10 - A8 | 2.23 | A13 - A8 | 2.23 | 0.00 | dynamic, diverse from other leg |  |  |
| 78 | A13–A9 | A13 - A8 - A9 | 7.67 | A13 - A6 - A9 | 13.29 | 5.62 | A13 - A10 - A8 - A11 - A9 | 7.68 | ✓ |

## Files

| File | Contents |
|---|---|
| [`lsp_plan.csv`](lsp_plan.csv) | 156 LSPs: name, head/tail, primary ERO, hops, delay, skew, standby ERO, bandwidth, priority, FRR, diversity constraint |
| [`lsp_table.md`](lsp_table.md) | The per-flow table above |
| [`lsp_plan_report.txt`](lsp_plan_report.txt) | Full report, including worst load per link |
| `plan_normal.png` | Normal load at 2.38 G per LSP |
| `plan_worst_per_link.png` | Each link's worst load under any double failure |
| `plan_binding_failure.png` | The double failure that sets the limit |

## Rerun

From `2022-7-TE/`:

```bash
pip install networkx matplotlib numpy
python lsp_plan.py                     # 10 ms skew, 25 km metro rule, 3 ms latency slack
python lsp_plan.py --slack-ms 5        # trade more latency for more capacity
python lsp_plan.py --skew-ms 20        # larger receiver buffers
```
