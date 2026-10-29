"""Figure: the core of each epic's moral-event graph, at a size that reads in print.

Only the 16 actors with the most enacted moral role links are drawn in each epic, with the
links among them. Edges follow the role-consistent projection (the patient of harm and
justice, the recipient of care and reform; see E18), are coloured by their dominant
category, and their width grows with the number of events. Figures that occur in both
epics are drawn as open circles. The full graphs are in the appendix figure
(figure_full_networks.py).

    PYTHONPATH=src python -m kappiyagraph.figure_core_networks
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch  # noqa: E402

from .graphs import expand, load_events  # noqa: E402
from .ner import load_lexicon  # noqa: E402
from .paths import RESULTS  # noqa: E402
from .plotting import CM, EPIC_NAME, FULL, INK, MUTED, VAL_COLOR, name, save  # noqa: E402
from .schema import EPICS, is_enacted  # noqa: E402

N_CORE = 16
SHARED = {"kannaki", "kovalan", "madhavi", "manimekalai", "chenguttuvan", "masattuvan", "kovalan_ancestor",
          "manimekala_deity", "madurapati", "kanaka", "vijaya", "madurai", "puhar"}


def projected(events, lexicon) -> tuple[nx.DiGraph, dict]:
    H = nx.DiGraph()
    vals = defaultdict(Counter)
    for e in events:
        if not is_enacted(e) or e["moral_valence"] == "NONE":
            continue
        role = "target" if e["moral_valence"] in ("HARM", "JUSTICE") else (
            "beneficiary" if e["beneficiary"] else "target")
        for a in expand(e["initiator"], lexicon):
            for b in expand(e[role], lexicon):
                if a != b:
                    w = H.get_edge_data(a, b, {"weight": 0})["weight"]
                    H.add_edge(a, b, weight=w + 1)
                    vals[(a, b)][e["moral_valence"]] += 1
    return H, {k: c.most_common(1)[0][0] for k, c in vals.items()}


def layout(C: nx.DiGraph, seed: int) -> dict:
    U = nx.Graph(C.to_undirected())
    for _, _, d in U.edges(data=True):
        d["dist"] = 1.0 / (1.0 + math.log1p(d.get("weight", 1)))
    for v in C:
        U.add_node(v)
    comps = list(nx.connected_components(U))
    big = max(comps, key=len)
    p = {}
    if len(big) > 2:  # try 30 starting layouts and keep the one whose closest pair of nodes is farthest apart
        S = U.subgraph(sorted(big))
        best = -1.0
        for start_seed in range(30):
            q = nx.kamada_kawai_layout(S, pos=nx.spring_layout(S, seed=start_seed), weight="dist")
            pts = np.array([q[v] for v in S])
            pts = (pts - pts.min(axis=0)) / np.ptp(pts, axis=0).max()
            d = np.sqrt(((pts[:, None] - pts[None]) ** 2).sum(-1)) + np.eye(len(pts)) * 9
            if d.min() > best:
                best, p = d.min(), q
    rest = [v for v in C if v not in p]
    for i, v in enumerate(rest):           # isolates of the core, placed along the bottom
        p[v] = np.array([-1.0 + 2.0 * (i + 0.5) / max(1, len(rest)), -1.25])
    return p


def place_labels(ax, fig, C, pos, r, centre, lexicon):
    renderer = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    taken = [(p[0] - r[v], p[1] - r[v], p[0] + r[v], p[1] + r[v]) for v, p in pos.items()]
    edge_pts = []  # points along each edge, so that labels avoid sitting on lines
    for a, b in C.edges():
        for t in np.linspace(0.15, 0.85, 9):
            q = pos[a] * (1 - t) + pos[b] * t
            edge_pts.append((q[0] - 0.008, q[1] - 0.008, q[0] + 0.008, q[1] + 0.008))

    def overlap(b, boxes):
        return sum(max(0, min(b[2], o[2]) - max(b[0], o[0])) * max(0, min(b[3], o[3]) - max(b[1], o[1]))
                   for o in boxes)

    for v in sorted(C, key=lambda v: -r[v]):
        label = name(v, lexicon)
        t = ax.text(0, 0, label, fontsize=7)
        bb = t.get_window_extent(renderer)
        t.remove()
        (x0, y0), (x1, y1) = inv.transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
        w, h = x1 - x0, y1 - y0
        d = pos[v] - centre
        base = math.atan2(d[1], d[0]) if np.linalg.norm(d) > 1e-6 else math.pi / 2
        best = None
        for k in range(16):
            ang = base + (k // 2 + 0.0) * (math.pi / 8) * (1 if k % 2 == 0 else -1)
            for gap in (0.005, 0.03):
                off = r[v] + gap
                cx, cy = pos[v][0] + off * math.cos(ang), pos[v][1] + off * math.sin(ang)
                bx0 = cx if math.cos(ang) > 0.3 else cx - w if math.cos(ang) < -0.3 else cx - w / 2
                by0 = cy if math.sin(ang) > 0.3 else cy - h if math.sin(ang) < -0.3 else cy - h / 2
                box = (bx0, by0, bx0 + w, by0 + h)
                own = (pos[v][0] - r[v], pos[v][1] - r[v], pos[v][0] + r[v], pos[v][1] + r[v])
                (xa, xb), (ya, yb) = ax.get_xlim(), ax.get_ylim()
                outside = max(0, xa - box[0]) + max(0, box[2] - xb) + max(0, ya - box[1]) + max(0, box[3] - yb)
                cost = overlap(box, [b for b in taken if b != own]) * 10 + overlap(box, edge_pts) + gap * 1e-3 + outside
                if best is None or cost < best[0] - 1e-9:
                    best = (cost, box)
                if cost < 1e-4:
                    break
            if best[0] < 1e-4:
                break
        box = best[1]
        pad = 0.15 * h  # keep a little air around each label, so neighbouring labels do not touch
        taken.append((box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad))
        ax.text(box[0], box[1], label, fontsize=7, color=INK, ha="left", va="bottom", zorder=4,
                path_effects=[pe.withStroke(linewidth=2, foreground="white")])


def figure():
    lexicon = load_lexicon()
    events = load_events()
    fig, axes = plt.subplots(1, 2, figsize=(FULL, 8.6 * CM))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.88, bottom=0.09, wspace=0.08)
    counts = {}
    for ax, ep, seed in zip(axes, EPICS, (3, 5), strict=True):
        H, val = projected([e for e in events if e["epic"] == ep], lexicon)
        strength = {v: H.degree(v, weight="weight") for v in H}
        giant = max(nx.weakly_connected_components(H), key=len)
        # the N_CORE strongest actors that stay connected: walk down the ranking (ties broken by id,
        # so the result does not depend on set order) and add an actor once it links to the core
        ranked = sorted(giant, key=lambda v: (-strength[v], v))
        U = H.to_undirected(as_view=True)
        core = [ranked[0]]
        while len(core) < N_CORE:
            nxt = next((v for v in ranked if v not in core and any(u in core for u in U[v])), None)
            if nxt is None:
                break
            core.append(nxt)
        C = nx.DiGraph()  # built explicitly: H.subgraph() iterates in set order, which varies run to run
        C.add_nodes_from(core)
        C.add_edges_from((a, b, d) for a, b, d in H.edges(data=True) if a in C and b in C)
        counts[ep] = {"characters": H.number_of_nodes(), "directed_pairs": H.number_of_edges(), "core": len(C)}
        pos = layout(C, seed)
        centre = np.mean(list(pos.values()), axis=0)
        r = {v: 0.035 + 0.012 * math.sqrt(strength[v]) for v in C}
        xs = [p[0] for p in pos.values()]
        ys = [p[1] for p in pos.values()]
        ax.set_aspect("equal")
        ax.set_xlim(min(xs) - 0.45, max(xs) + 0.45)
        ax.set_ylim(min(ys) - 0.25, max(ys) + 0.25)
        fig.canvas.draw()
        bbox = ax.get_window_extent()
        pt_per_unit = bbox.width / fig.dpi * 72 / (ax.get_xlim()[1] - ax.get_xlim()[0])
        for a, b, d in C.edges(data=True):
            ax.add_patch(FancyArrowPatch(tuple(pos[a]), tuple(pos[b]), arrowstyle="-|>", mutation_scale=5,
                                         lw=0.4 + 0.35 * min(d["weight"], 6), color=VAL_COLOR[val[(a, b)]],
                                         alpha=0.85, connectionstyle="arc3,rad=0.14", zorder=1,
                                         shrinkA=r[a] * pt_per_unit, shrinkB=r[b] * pt_per_unit + 1.2))
        for v in C:
            shared = v in SHARED
            ax.add_patch(Circle(tuple(pos[v]), r[v], fc="#cfc9e6" if shared else "#3b3a36",
                                ec="#5b4a9e" if shared else "white", lw=1.0 if shared else 0.4, zorder=3))
        fig.canvas.draw()
        place_labels(ax, fig, C, pos, r, centre, lexicon)
        x_title = 0.02 if ep == EPICS[0] else 0.52
        fig.text(x_title, 0.965, EPIC_NAME[ep], fontsize=8.5, style="italic", color=INK, va="top")
        fig.text(x_title, 0.915, f"the {N_CORE} most connected of {H.number_of_nodes()} characters", fontsize=7,
                 color=MUTED, va="top")
        ax.axis("off")
    handles = [Line2D([0], [0], color=c, lw=1.6, label=v.title()) for v, c in VAL_COLOR.items()]
    handles += [Line2D([0], [0], marker="o", ls="none", ms=5, mfc="#cfc9e6", mec="#5b4a9e", label="in both epics")]
    fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False, fontsize=7, bbox_to_anchor=(0.5, -0.01))
    save(fig, "core_networks")
    (RESULTS / "graphs" / "core_network_sizes.json").write_text(json.dumps(counts, indent=1), encoding="utf-8")


if __name__ == "__main__":
    figure()
