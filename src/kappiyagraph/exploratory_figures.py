"""Static figures for the repository (results/exploratory_figures/*.png). Labels are transliterated
(no Tamil font is assumed). Colours: palette slots 1-2 (blue = Silappatikaram,
orange = Manimekalai); the sequential map is a single blue ramp."""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx

from .paths import RESULTS

C = {"silappatikaram": "#2a78d6", "manimekalai": "#eb6834"}
NAME = {"silappatikaram": "Silappatikāram", "manimekalai": "Maṇimēkalai"}
INK, MUTED, GRID = "#2b2b29", "#6b6a63", "#e4e3dd"
VALS = ["CARE", "HARM", "JUSTICE", "REFORM"]


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.yaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def fig_action_discourse(r8, out):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    panels = (("R_action", "Enacted events (R_action)"), ("R_discourse", "Discussed events (R_discourse)"))
    for ax, (key, title) in zip(axes, panels, strict=True):
        for j, ep in enumerate(C):
            xs = [i + (j - 0.5) * 0.36 for i in range(len(VALS))]
            ys = [r8["default"][v][ep][key] or 0 for v in VALS]
            ci = [r8["default"][v][ep][key + "_ci95"] for v in VALS]
            err = [[y - (c[0] or 0) for y, c in zip(ys, ci, strict=True)],
                   [(c[1] or 0) - y for y, c in zip(ys, ci, strict=True)]]
            ax.bar(xs, ys, width=0.34, color=C[ep], label=NAME[ep], edgecolor="white", linewidth=2)
            ax.errorbar(xs, ys, yerr=err, fmt="none", ecolor=INK, elinewidth=1, capsize=3)
        ax.set_xticks(range(len(VALS)))
        ax.set_xticklabels(VALS)
        ax.set_title(title, fontsize=11, color=INK, loc="left")
        style(ax)
    axes[0].set_ylabel("share of events in the partition", color=MUTED, fontsize=9)
    axes[0].legend(frameon=False, fontsize=9)
    fig.text(0.01, 0.005, "Curated silver event graph; section 0 excluded; 95% section-block bootstrap intervals.",
             fontsize=8, color=MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out, dpi=180)
    plt.close(fig)


def fig_profiles(r8, out):
    rows = [(k, v) for k, v in r8["actor_profiles"].items() if v["n_events"] >= 15]
    cols = [f"{v}_initiated" for v in VALS] + [f"{v}_received" for v in VALS]
    mat = [[v[c] for c in cols] for _, v in rows]
    fig, ax = plt.subplots(figsize=(8.5, 0.42 * len(rows) + 1.6))
    im = ax.imshow(mat, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels([c.replace("_", "\n") for c in cols], fontsize=8, color=MUTED)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([("SIL  " if k.startswith("sil") else "MAN  ") + k.split(":")[1] for k, _ in rows],
                       fontsize=9, color=INK)
    hi = max(max(r) for r in mat) or 1
    for i, r in enumerate(mat):
        for j, x in enumerate(r):
            if x:
                ax.text(j, i, x, ha="center", va="center", fontsize=8, color="white" if x > hi * 0.55 else INK)
    ax.set_title("Actor agency profiles: enacted moral events initiated / received", fontsize=11, color=INK, loc="left")
    for s in ax.spines.values():
        s.set_visible(False)
    fig.colorbar(im, ax=ax, fraction=0.03)
    fig.tight_layout()
    fig.savefig(out, dpi=180)
    plt.close(fig)


def fig_networks(out):
    fig, axes = plt.subplots(1, 2, figsize=(13, 6.5))
    for ax, ep in zip(axes, C, strict=True):
        G = nx.read_graphml(str(RESULTS / "graphs" / f"event_graph_{ep}.graphml"))
        strength = {n: G.degree(n, weight="weight") for n in G}
        keep = sorted(strength, key=lambda n: -strength[n])[:25]
        H = G.subgraph(keep).copy()
        pos = nx.spring_layout(H, seed=3, k=1.1, weight="weight")
        widths = [0.6 + 0.4 * d["weight"] for *_, d in H.edges(data=True)]
        nx.draw_networkx_edges(H, pos, ax=ax, edge_color="#b9b8b0", width=widths,
                               arrows=True, arrowsize=9, connectionstyle="arc3,rad=0.08")
        nx.draw_networkx_nodes(H, pos, ax=ax, node_color=C[ep], node_size=[60 + 25 * strength[n] for n in H],
                               edgecolors="white", linewidths=2)
        top = sorted(H, key=lambda n: -strength[n])[:12]
        nx.draw_networkx_labels(H, pos, ax=ax, labels={n: n.replace("_", " ") for n in top},
                                font_size=8, font_color=INK)
        ax.set_title(f"{NAME[ep]}: top-25 actors, enacted moral events", fontsize=11, color=INK, loc="left")
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(out, dpi=170)
    plt.close(fig)


def main():
    d = RESULTS / "exploratory_figures"
    d.mkdir(exist_ok=True)
    r8 = json.loads((RESULTS / "comparison" / "moral_agency.json").read_text())
    fig_action_discourse(r8, d / "fig_action_vs_discourse.png")
    fig_profiles(r8, d / "fig_actor_profiles.png")
    fig_networks(d / "fig_event_networks.png")
    print(sorted(p.name for p in d.iterdir()))


if __name__ == "__main__":
    main()
