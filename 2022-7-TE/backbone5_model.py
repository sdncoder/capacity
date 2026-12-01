"""
2022-7-TE network model (NetworkX)

Builds the Backbone1 core: 13 sites, A1-A13, numbered west to east (then
north to south) across the schematic. Site names are anonymized; the links
come from backbone1.csv (a, z, links, bw, km). Cloud on-ramps can be added in
CLOUDS (none are defined).

Each Backbone1 link carries an estimated one-way latency from its
great-circle distance:

    latency_ms = km * ROUTE_FACTOR * FIBER_US_PER_KM / 1000

  - km             : great-circle distance between the two sites
  - ROUTE_FACTOR   : fiber path is longer than the straight line (1.3 typical)
  - FIBER_US_PER_KM: light in single-mode fiber, ~4.9 us/km (n ~= 1.468)
  - Propagation only: excludes equipment, queueing and serialization delay

Styling
  - Backbone1 nodes : white, dark outline, labelled with the site ID
  - Clouds (if any) : cloud shape, labelled
  - All links       : straight lines, drawn beneath the nodes
  - All links       : labelled with estimated latency (ms)
  - Every line is checked to clear every node it doesn't terminate on

Usage
  pip install networkx matplotlib
  python backbone5_model.py [backbone1.csv] [output.png]
"""

import csv
import math
import sys

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.patches import FancyBboxPatch

# Latency model
ROUTE_FACTOR = 1.3
FIBER_US_PER_KM = 4.9

# Site pairs in the same metro (great-circle km). Any pair not listed is far
# apart (more than 100 km), so metro grouping thresholds up to 100 km behave
# exactly as they would with full site coordinates.
METRO_KM = {
    ("A8", "A11"): 2.1,
    ("A10", "A13"): 11.4,
    ("A3", "A4"): 20.5,
}

# Schematic positions for Backbone1 sites (west -> east), fixed so the
# core reads like a map and no link passes through another node.
BACKBONE_POS = {
    "A1": (0.0, 6.0),   "A2": (0.0, 2.0),
    "A3": (4.0, 7.0),   "A4": (4.0, 4.0),
    "A5": (7.0, 2.0),
    "A6": (8.0, 8.0),   "A7": (8.0, 0.0),
    "A8": (11.0, 5.5),  "A9": (11.0, 1.5),
    "A10": (12.0, 9.5),
    "A11": (14.0, 4.5), "A12": (14.0, -0.5),
    "A13": (15.0, 8.5),
}

# Cloud on-ramps: name -> (homing sites, schematic position, {site: km})
# e.g. "AWS East": (("A13", "A12"), (17.6, 4.0), {"A13": 351.0, "A12": 1498.0})
CLOUDS = {}
CLOUD_W, CLOUD_H = 1.9, 1.0      # cloud box size in layout units
NODE_CLEAR = 0.45                # min gap between a line and a node it skips


def site_key(n):
    """Natural sort key: A2 before A10; non-site names (clouds) last."""
    return (0, int(n[1:])) if n[:1] == "A" and n[1:].isdigit() else (1, n)


def clean(v):
    return str(v).strip() if v not in (None, "") else None


# ---------------------------------------------------------------- load

def load(path):
    backbone = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            a, z = clean(r["a"]), clean(r["z"])
            if a and z:
                backbone.append((a, z, int(r["links"] or 1), clean(r["bw"]),
                                 float(r["km"])))
    return backbone


def metro_km(u, v):
    """Distance between two sites if they share a metro, else None."""
    return METRO_KM.get((u, v), METRO_KM.get((v, u)))


# ---------------------------------------------------------------- latency

def latency_ms(km):
    return km * ROUTE_FACTOR * FIBER_US_PER_KM / 1000.0


# ---------------------------------------------------------------- graph

def build_graph(backbone):
    G = nx.Graph()
    dupes = []

    for a, z, links, bw, km in backbone:
        for n in (a, z):
            G.add_node(n, role="backbone1")
        if G.has_edge(a, z):
            dupes.append((a, z))
            continue
        G.add_edge(a, z, role="backbone1", links=links, bw=bw, km=km,
                   latency_ms=latency_ms(km))

    for name, (hubs, _, kms) in CLOUDS.items():
        G.add_node(name, role="cloud")
        for hub in hubs:
            G.add_edge(hub, name, role="cloud", km=kms[hub],
                       latency_ms=latency_ms(kms[hub]))

    return G, dupes


# ---------------------------------------------------------------- layout

def layout(G):
    pos = {}
    for n, d in G.nodes(data=True):
        if d["role"] == "cloud":
            pos[n] = CLOUDS[n][1]
        else:
            pos[n] = BACKBONE_POS.get(n, (7.0, 4.0))
    return pos


def seg_point_dist(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def check_visibility(G, pos):
    """Every line must clear every node it doesn't terminate on."""
    problems = []
    for u, v in G.edges():
        for n in G.nodes:
            if n in (u, v):
                continue
            clear = NODE_CLEAR + (CLOUD_H / 2 if G.nodes[n]["role"] == "cloud" else 0)
            d = seg_point_dist(pos[n], pos[u], pos[v])
            if d < clear:
                problems.append(f"{u}-{v} passes {d:.2f} from {n}")
    return problems


# Where along each backbone link to place its latency label (0.5 = middle).
# Shifted off the midpoint where two links cross.
LABEL_POS = {
    ("A1", "A4"): 0.30, ("A3", "A2"): 0.30,
    ("A4", "A10"): 0.35, ("A13", "A6"): 0.62,
    ("A11", "A6"): 0.30, ("A6", "A9"): 0.40,
    ("A6", "A5"): 0.55, ("A8", "A13"): 0.30,
    ("A9", "A8"): 0.40, ("A10", "A13"): 0.5,
}


def node_label(n):
    """Node label: the site ID."""
    return n


def fmt_ms(ms):
    return f"{ms:.2f} ms" if ms < 1 else f"{ms:.1f} ms"


# ---------------------------------------------------------------- draw

def draw(G, pos, out):
    bb = [n for n, d in G.nodes(data=True) if d["role"] == "backbone1"]
    clouds = [n for n, d in G.nodes(data=True) if d["role"] == "cloud"]

    fig, ax = plt.subplots(figsize=(18, 11))
    fig.patch.set_facecolor("white")

    # Straight lines, beneath the nodes
    nx.draw_networkx_edges(G, pos, edgelist=list(G.edges()), ax=ax,
                           edge_color="#1f1f1f", width=2.2, arrows=False)

    nx.draw_networkx_nodes(G, pos, nodelist=bb, ax=ax, node_size=950,
                           node_color="white", edgecolors="#1f1f1f",
                           linewidths=2.0)
    nx.draw_networkx_labels(G, pos, labels={n: node_label(n) for n in bb}, ax=ax,
                            font_size=11, font_weight="bold", font_color="#1f1f1f")

    # Clouds: rounded box with the cloud name
    for n in clouds:
        x, y = pos[n]
        ax.add_patch(FancyBboxPatch(
            (x - CLOUD_W / 2, y - CLOUD_H / 2), CLOUD_W, CLOUD_H,
            boxstyle="round,pad=0,rounding_size=0.45", fc="white",
            ec="#1f1f1f", lw=2.0, zorder=4))
        ax.text(x, y, n, ha="center", va="center", fontsize=12,
                fontweight="bold", color="#1f1f1f", zorder=5)

    # Latency labels on every link
    for u, v in G.edges():
        ms = G.edges[u, v].get("latency_ms")
        if ms is None:
            continue
        t = LABEL_POS.get((u, v), LABEL_POS.get((v, u), 0.5))
        if (v, u) in LABEL_POS:
            t = 1 - t
        x = pos[u][0] + (pos[v][0] - pos[u][0]) * t
        y = pos[u][1] + (pos[v][1] - pos[u][1]) * t
        ax.text(x, y, fmt_ms(ms), fontsize=8.5, color="#1f1f1f",
                ha="center", va="center", zorder=5,
                bbox=dict(boxstyle="round,pad=0.22", fc="white",
                          ec="#1f1f1f", lw=0.6))

    ax.set_title("2022-7-TE — Backbone1 "
                 "(estimated one-way latency)", fontsize=15, pad=14)
    fig.text(0.5, 0.02,
             f"Latency = great-circle distance × {ROUTE_FACTOR} route factor × "
             f"{FIBER_US_PER_KM} µs/km fiber propagation. "
             "Excludes equipment and queueing delay.",
             ha="center", fontsize=9.5, color="#555555")
    ax.axis("off")
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    ax.set_xlim(min(xs) - 0.8, max(xs) + 0.8)
    ax.set_ylim(min(ys) - 0.8, max(ys) + 0.8)
    plt.tight_layout(rect=(0, 0.04, 1, 1))
    plt.savefig(out, dpi=200, facecolor="white")
    print(f"Saved {out}")


# ---------------------------------------------------------------- main

def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "backbone1.csv"
    out = sys.argv[2] if len(sys.argv) > 2 else "backbone5_model.png"

    G, dupes = build_graph(load(src))

    bb = [n for n, d in G.nodes(data=True) if d["role"] == "backbone1"]
    clouds = [n for n, d in G.nodes(data=True) if d["role"] == "cloud"]
    n_bb = sum(1 for *_, d in G.edges(data=True) if d["role"] == "backbone1")
    print(f"Backbone1 nodes: {len(bb)}   Clouds: {', '.join(clouds) or 'none'}")
    print(f"Backbone1 links: {n_bb}   Cloud links: {G.number_of_edges() - n_bb}")
    print(f"Connected: {nx.is_connected(G)}")
    core = nx.Graph(G.subgraph(bb))
    print(f"Backbone articulation points: {list(nx.articulation_points(core)) or 'none'}")
    if dupes:
        print("Duplicate rows skipped:", ", ".join(f"{a}-{z}" for a, z in dupes))

    print("\nLink latency (one-way, estimated)")
    rows = sorted(G.edges(data=True), key=lambda e: -e[2].get("latency_ms", 0))
    for u, v, d in rows:
        print(f"  {u:>8} - {v:<8} {d['km']:7.0f} km  {d['latency_ms']:6.2f} ms")

    seen = {}
    for n in bb:
        seen.setdefault(node_label(n), []).append(n)
    print("Node labels:", ", ".join(f"{n}={node_label(n)}" for n in sorted(bb)))
    clash = {k: v for k, v in seen.items() if len(v) > 1}
    if clash:
        print("Duplicate labels:", "; ".join(f"{k} = {', '.join(v)}" for k, v in clash.items()))

    pos = layout(G)
    bad = check_visibility(G, pos)
    print("\nLine visibility:", "all clear" if not bad else "; ".join(bad))
    draw(G, pos, out)


if __name__ == "__main__":
    main()
