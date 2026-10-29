"""Figure 1: the two epics' moral-agency networks side by side, linked through shared figures.

All actors in the enacted moral-event graph are drawn: the largest component and every
smaller component. Entities that appear in both epics sit on the inner edge of each
panel at the same height and are joined across the gutter. Labels are placed by a
greedy collision-avoiding search, so no label overlaps another label or a node.

Coordinates are in centimetres on a 16 x 20 cm canvas (A4 text width).

    PYTHONPATH=src python -m kappiyagraph.figure_full_networks
"""
from __future__ import annotations

import math
import random

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch  # noqa: E402

from .graphs import collapse, event_graph, load_events  # noqa: E402
from .ner import load_lexicon  # noqa: E402
from .plotting import EPIC_NAME, INK, MUTED, VAL_COLOR, dominant_valence, name, save  # noqa: E402

W, H = 16.0, 20.0
PT = 2.54 / 72                      # 1 pt in cm
LABEL_PT = 7.0
SHARED = ["kannaki", "kovalan", "madhavi", "manimekalai", "chenguttuvan", "masattuvan", "kovalan_ancestor",
          "manimekala_deity", "madurapati", "sangaman", "kanaka", "vijaya", "madurai", "puhar", "bhuta_catukkam"]
PANEL = {"silappatikaram": dict(x0=0.15, x1=6.15, col=6.7), "manimekalai": dict(x0=9.85, x1=15.85, col=9.3)}
MAIN_Y = (4.0, 17.6)
SMALL_Y = (1.2, 3.4)
TINTS = ["#d9e6f6", "#fde1d3", "#d4efe3", "#fbe8bf", "#f4d9e6", "#e4e0f2", "#e8efd2", "#f1e1d0", "#d7eef2"]
NODE_COLOR, BRIDGE_RING, LINK = "#3b3a36", "#c9302c", "#8e7cc3"


def text_size(text: str, pt: float, weight="normal") -> tuple[float, float]:
    """Approximate rendered size (cm) of a label in a Times-like font."""
    fig = plt.figure()
    t = fig.text(0, 0, text, fontsize=pt, fontweight=weight)
    fig.canvas.draw()
    bb = t.get_window_extent(fig.canvas.get_renderer())
    plt.close(fig)
    return bb.width / fig.dpi * 2.54, bb.height / fig.dpi * 2.54 * 0.86


def remove_overlap(pos: dict, fixed: set, min_d: float, box, iters: int = 400) -> None:
    keys = list(pos)
    x0, x1, y0, y1 = box
    for _ in range(iters):
        moved = False
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                a, b = keys[i], keys[j]
                d = pos[a] - pos[b]
                dist = float(np.hypot(*d))
                if dist < min_d:
                    push = (min_d - dist) / 2 + 1e-3
                    u = d / dist if dist > 1e-6 else np.array([random.random() - .5, random.random() - .5])
                    if a not in fixed:
                        pos[a] = pos[a] + u * push
                    if b not in fixed:
                        pos[b] = pos[b] - u * push
                    moved = True
        for k in keys:
            if k not in fixed:
                pos[k] = np.array([min(max(pos[k][0], x0), x1), min(max(pos[k][1], y0), y1)])
        if not moved:
            break


def fit_into(pos: dict, keys, box) -> None:
    pts = np.array([pos[k] for k in keys])
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    span = np.where(hi - lo > 1e-9, hi - lo, 1.0)
    x0, x1, y0, y1 = box
    for k in keys:
        rel = (pos[k] - lo) / span
        pos[k] = np.array([x0 + rel[0] * (x1 - x0), y0 + rel[1] * (y1 - y0)])


def kk(G: nx.Graph, seed=7) -> dict:
    U = nx.Graph(G)
    for _, _, d in U.edges(data=True):
        d["dist"] = 1.0 / (1.0 + math.log1p(d.get("weight", 1)))
    start = nx.spring_layout(U, seed=seed)
    p = nx.kamada_kawai_layout(U, pos=start, weight="dist")
    pts = np.array(list(p.values()))
    c = pts.mean(axis=0)
    out = {}
    for v, q in p.items():
        d = q - c
        r = np.linalg.norm(d)
        out[v] = c + (d / r * r ** 0.6 if r > 0 else d)
    return out


def layout_epic(H: nx.DiGraph, ep: str, shared_y: dict) -> tuple[dict, list[set]]:
    P = PANEL[ep]
    U = nx.Graph(H.to_undirected())
    comps = sorted(nx.connected_components(U), key=len, reverse=True)
    giant = comps[0]
    pos = {}
    inner_gap = 0.55
    if ep == "silappatikaram":
        main_box = (P["x0"], P["col"] - inner_gap, *MAIN_Y)
    else:
        main_box = (P["col"] + inner_gap, P["x1"], *MAIN_Y)
    p0 = kk(U.subgraph(giant))
    pos.update({v: np.array(q) for v, q in p0.items()})
    fit_into(pos, list(giant), main_box)
    fixed = set()
    for v, y in shared_y.items():
        if v in H:
            pos[v] = np.array([P["col"], y])
            fixed.add(v)
    sub = U.subgraph(giant)
    sp = nx.spring_layout(sub, pos={v: tuple(pos[v]) for v in giant}, fixed=[v for v in giant if v in fixed] or None,
                          k=1.0, iterations=150, seed=3, weight=None)
    for v in giant:
        pos[v] = np.array(sp[v])
    free = [v for v in giant if v not in fixed]
    if free:
        fit_into(pos, free, main_box)
    gpos = {v: pos[v] for v in giant}
    remove_overlap(gpos, fixed, 0.58, (main_box[0], main_box[1] + 0.3, main_box[2], main_box[3]))
    pos.update(gpos)

    # smaller components in a strip along the bottom of the panel
    small = [c for c in comps[1:]]
    x_lo = P["x0"] if ep == "silappatikaram" else P["col"] + inner_gap
    x_hi = (P["col"] - inner_gap) if ep == "silappatikaram" else P["x1"]
    per_row = 4
    rows = math.ceil(len(small) / per_row) if small else 0
    cell_w = (x_hi - x_lo) / per_row
    cell_h = (SMALL_Y[1] - SMALL_Y[0]) / max(rows, 1)
    for i, comp in enumerate(small):
        r, c = divmod(i, per_row)
        cx = x_lo + (c + 0.5) * cell_w
        cy = SMALL_Y[1] - (r + 0.5) * cell_h
        members = sorted(comp)
        anchors = [v for v in members if v in fixed]
        if anchors:
            direction = -1 if ep == "silappatikaram" else 1
            others = [v for v in members if v not in fixed]
            for j, v in enumerate(others):
                nbrs = [a for a in anchors if U.has_edge(v, a)] or anchors
                ay = float(np.mean([pos[a][1] for a in nbrs]))
                dx = direction * (1.0 + 0.55 * (j % 2))
                pos[v] = np.array([P["col"] + dx, ay + 0.35 * (j - (len(others) - 1) / 2)])
            continue
        n = len(members)
        for j, v in enumerate(members):
            ang = 2 * math.pi * j / n
            rad = 0 if n == 1 else (0.32 if n == 2 else 0.38)
            pos[v] = np.array([cx + rad * math.cos(ang) * 1.4, cy + rad * math.sin(ang) * 0.75])
    return pos, [set(c) for c in nx.algorithms.community.greedy_modularity_communities(U.subgraph(giant),
                                                                                         weight="weight")]


class Placer:
    """Greedy label placement around points, avoiding labels, nodes and reserved boxes."""

    def __init__(self):
        self.boxes = []

    def free(self, b) -> bool:
        x0, y0, x1, y1 = b
        return all(x1 <= a0 or x0 >= a1 or y1 <= b0 or y0 >= b1 for a0, b0, a1, b1 in self.boxes)

    def reserve(self, b):
        self.boxes.append(b)

    def place(self, x, y, w, h, r, bounds):
        bx0, bx1 = bounds
        for scale in (1.0, 1.7, 2.6, 3.8, 5.2):
            d = r * scale
            cands = [(d, -h / 2, "left"), (-d - w, -h / 2, "left"), (-w / 2, d, "left"), (-w / 2, -d - h, "left"),
                     (d * .75, d * .55, "left"), (d * .75, -d * .55 - h, "left"),
                     (-d * .75 - w, d * .55, "left"), (-d * .75 - w, -d * .55 - h, "left")]
            for dx, dy, _ in cands:
                b = (x + dx, y + dy, x + dx + w, y + dy + h)
                if b[0] < bx0 or b[2] > bx1 or b[1] < 1.15 or b[3] > H - 1.3:
                    continue
                if self.free(b):
                    self.reserve(b)
                    return b, scale > 2.6
        return None, False


def figure():
    lexicon = load_lexicon()
    events = load_events()
    graphs = {ep: event_graph([e for e in events if e["epic"] == ep], lexicon) for ep in PANEL}
    Hs = {ep: collapse(G) for ep, G in graphs.items()}
    shared = [v for v in SHARED if all(v in Hs[ep] for ep in PANEL)]

    # common heights for shared entities, ordered by their mean height in provisional layouts
    provisional = {}
    for Hd in Hs.values():
        U = nx.Graph(Hd.to_undirected())
        giant = max(nx.connected_components(U), key=len)
        p = kk(U.subgraph(giant))
        ys = np.array([q[1] for q in p.values()])
        for v in shared:
            if v in p:
                provisional.setdefault(v, []).append((p[v][1] - ys.min()) / (ys.max() - ys.min() + 1e-9))
    order = sorted(shared, key=lambda v: -np.mean(provisional.get(v, [0.5])))
    ys = np.linspace(MAIN_Y[1] - 0.4, MAIN_Y[0] + 0.4, len(order))
    shared_y = dict(zip(order, ys, strict=True))

    fig = plt.figure(figsize=(W / 2.54, H / 2.54))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    placer = Placer()

    positions = {}
    for ep, Hd in Hs.items():
        pos, comms = layout_epic(Hd, ep, shared_y)
        positions[ep] = pos
        strength = {v: Hd.degree(v, weight="weight") for v in Hd}
        between = nx.betweenness_centrality(Hd, normalized=True)
        bridges = sorted(Hd, key=lambda v: -between.get(v, 0))[:4]
        valence = dominant_valence(graphs[ep])
        P = PANEL[ep]

        # community halos
        for i, comm in enumerate(sorted(comms, key=len, reverse=True)):
            if len(comm) < 3:
                continue
            for v in comm:
                ax.add_patch(Circle(tuple(pos[v]), 0.36, color=TINTS[i % len(TINTS)], alpha=0.75, lw=0, zorder=0))

        # edges
        radius = {v: (0.055 + 0.022 * math.sqrt(strength[v])) for v in Hd}
        for a, b, d in Hd.edges(data=True):
            color = VAL_COLOR.get(valence.get((a, b)), "#b9b8b0")
            arrow = FancyArrowPatch(tuple(pos[a]), tuple(pos[b]), arrowstyle="-|>", mutation_scale=3.2,
                                    lw=0.3 + 0.18 * min(d["weight"], 6), color=color, alpha=0.8,
                                    connectionstyle="arc3,rad=0.12", zorder=1,
                                    shrinkA=radius[a] / PT, shrinkB=radius[b] / PT + 0.6)
            ax.add_patch(arrow)

        # nodes
        for v in Hd:
            r = radius[v]
            ax.add_patch(Circle(tuple(pos[v]), r, color=NODE_COLOR, ec="white", lw=0.35, zorder=3))
            if v in bridges:
                ax.add_patch(Circle(tuple(pos[v]), r + 0.06, fill=False, ec=BRIDGE_RING, lw=0.6, zorder=3))
            placer.reserve((pos[v][0] - r, pos[v][1] - r, pos[v][0] + r, pos[v][1] + r))

        # titles
        x_title = P["x0"] if ep == "silappatikaram" else P["col"] + 0.55
        n_comp = nx.number_weakly_connected_components(Hd)
        ax.text(x_title, H - 0.55, EPIC_NAME[ep], fontsize=9, style="italic", color=INK, va="top")
        ax.text(x_title, H - 1.05, f"{Hd.number_of_nodes()} characters · {Hd.number_of_edges()} directed pairs · "
                f"{n_comp} components", fontsize=7, color=MUTED, va="top")
        ax.text(x_title, SMALL_Y[1] + 0.25, "smaller components", fontsize=7, color=MUTED, style="italic")
        tw, th = text_size("smaller components", 7)
        placer.reserve((x_title, SMALL_Y[1] + 0.2, x_title + tw, SMALL_Y[1] + 0.3 + th))

    # cross-epic links and their labels in the gutter
    for v in shared:
        a, b = positions["silappatikaram"][v], positions["manimekalai"][v]
        ax.plot([a[0] + 0.1, b[0] - 0.1], [a[1], b[1]], color=LINK, lw=0.6, ls=(0, (2.2, 1.4)), zorder=1)
        label = name(v, lexicon)
        w, h = text_size(label, 7, "bold")
        cx = (a[0] + b[0]) / 2
        ax.text(cx, a[1], label, fontsize=7, fontweight="bold", color=INK, ha="center", va="center", zorder=5,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=LINK, lw=0.4))
        placer.reserve((cx - w / 2 - 0.1, a[1] - h / 2 - 0.08, cx + w / 2 + 0.1, a[1] + h / 2 + 0.08))

    # node labels: most connected first so they get the best spots
    for ep, Hd in Hs.items():
        pos = positions[ep]
        P = PANEL[ep]
        strength = {v: Hd.degree(v, weight="weight") for v in Hd}
        between = nx.betweenness_centrality(Hd, normalized=True)
        bridges = set(sorted(Hd, key=lambda v: -between.get(v, 0))[:4])
        bounds = (P["x0"] - 0.1, P["col"] + 0.25) if ep == "silappatikaram" else (P["col"] - 0.25, P["x1"] + 0.1)
        for v in sorted(Hd, key=lambda v: -strength[v]):
            if v in shared:
                continue
            label = name(v, lexicon)
            weight = "bold" if v in bridges else "normal"
            pt = LABEL_PT
            w, h = text_size(label, pt, weight)
            r = 0.055 + 0.022 * math.sqrt(strength[v]) + 0.05
            box, far = placer.place(pos[v][0], pos[v][1], w, h, r, bounds)
            if box is None:
                continue
            ax.text(box[0], box[1] + h * 0.08, label, fontsize=pt, fontweight=weight, color=INK, ha="left",
                    va="bottom", zorder=4, path_effects=[pe.withStroke(linewidth=1.6, foreground="white")])
            if far:
                cx = min(max(pos[v][0], box[0]), box[2])
                cy = min(max(pos[v][1], box[1]), box[3])
                ax.plot([pos[v][0], cx], [pos[v][1], cy], color="#9a9890", lw=0.25, zorder=2)

    # legend
    handles = [Line2D([0], [0], color=c, lw=1.4, label=v.title()) for v, c in VAL_COLOR.items()]
    handles += [Line2D([0], [0], marker="o", ls="none", ms=3.2, mfc=NODE_COLOR, mec="white", label="character"),
                Line2D([0], [0], marker="o", ls="none", ms=4.6, mfc=NODE_COLOR, mec=BRIDGE_RING, mew=0.7,
                       label="bridging character (top-4 betweenness)"),
                Line2D([0], [0], marker="o", ls="none", ms=7, mfc=TINTS[0], mec="none", label="community"),
                Line2D([0], [0], color=LINK, lw=0.8, ls=(0, (2.2, 1.4)), label="same figure in both epics")]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=3, frameon=False,
              fontsize=7, handlelength=1.8, columnspacing=1.4)
    save(fig, "full_event_graphs")


if __name__ == "__main__":
    figure()
