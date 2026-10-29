"""E9: temporal analysis, covering canto-level and cumulative agency and network rewiring.

Narrative time is the canto order (section_no 1-30). For each epic:
  * per-canto counts of enacted moral events by macro-category;
  * cumulative initiation shares per protagonist: after canto t, the share of all enacted
    moral initiations so far that each protagonist made;
  * rewiring: Jaccard similarity of directed actor pairs between consecutive narrative
    quarters (cantos 1-8, 9-15, 16-23, 24-30) and node turnover;
  * a "phase" table: dominant initiator and dominant category per quarter.
Cantos are narrative position only, not historical time. EMBEDDED_PAST events are kept at
the canto where they are told; the sensitivity check excludes them.

Outputs: results/comparison/canto_trajectories.json, results/comparison/canto_series.csv,
         results/exploratory_figures/fig_temporal_trajectories.png
"""
from __future__ import annotations

import csv
from collections import Counter

from .data import write_json
from .graphs import PROTAGONISTS, expand, load_events
from .ner import load_lexicon
from .paths import RESULTS
from .schema import EPICS, is_enacted
from .schema import VALENCES as VALS

QUARTERS = [(1, 8), (9, 15), (16, 23), (24, 30)]


def pairs(evs, lex):
    s = set()
    for e in evs:
        for a in expand(e["initiator"], lex):
            for r in ("target", "beneficiary"):
                for b in expand(e[r], lex):
                    if a and b and a != b:
                        s.add((a, b))
    return s


def run(evs, lex, drop_embedded=False):
    out = {}
    for ep in EPICS:
        E = [e for e in evs if e["epic"] == ep and is_enacted(e) and e["moral_valence"] != "NONE"]
        if drop_embedded:
            E = [e for e in E if e["narrative_status"] != "EMBEDDED_PAST"]
        per_canto = {s: Counter() for s in range(1, 31)}
        init = {s: Counter() for s in range(1, 31)}
        for e in E:
            per_canto[e["section_no"]][e["moral_valence"]] += 1
            for a in expand(e["initiator"], lex):
                init[e["section_no"]][a] += 1
        cum, cum_n, run_tot = {}, {}, Counter()
        tot = 0
        prot = [p for p in PROTAGONISTS if any(init[s][p] for s in init)]
        for s in range(1, 31):
            run_tot.update(init[s])
            tot += sum(init[s].values())
            cum[s] = {p: round(run_tot[p] / tot, 3) if tot else 0 for p in prot}
            cum_n[s] = tot
        quarters = []
        prev = None
        for lo, hi in QUARTERS:
            Q = [e for e in E if lo <= e["section_no"] <= hi]
            P = pairs(Q, lex)
            nodes = {x for p in P for x in p}
            ic = Counter(a for e in Q for a in expand(e["initiator"], lex))
            vc = Counter(e["moral_valence"] for e in Q)
            row = {"cantos": f"{lo}-{hi}", "n_events": len(Q), "n_pairs": len(P),
                   "top_initiators": ic.most_common(3),
                   "category_shares": {v: round(vc[v] / len(Q), 3) if Q else 0 for v in VALS}}
            if prev is not None:
                pp, pn = prev
                row["jaccard_pairs_vs_previous"] = round(len(P & pp) / len(P | pp), 3) if P | pp else None
                union = nodes | pn
                row["node_turnover_vs_previous"] = round(1 - len(nodes & pn) / len(union), 3) if union else None
            prev = (P, nodes)
            quarters.append(row)
        out[ep] = {"per_canto": {s: dict(c) for s, c in per_canto.items()},
                   "per_canto_initiations": {s: dict(c.most_common(5)) for s, c in init.items()},
                   "cumulative_initiation_share": cum, "cumulative_n": cum_n, "quarters": quarters}
    return out


def figure(res, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pal = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
    for ax, ep, title in zip(axes, EPICS, ("Silappatikāram", "Maṇimēkalai"), strict=True):
        cum = res[ep]["cumulative_initiation_share"]
        last = cum[30] if 30 in cum else cum[max(cum)]
        top = sorted(last, key=lambda p: -last[p])[:5]
        xs = [s for s in range(1, 31) if res[ep]["cumulative_n"][s] >= 10]   # hide unstable early shares
        for i, p in enumerate(top):
            ys = [cum[s][p] for s in xs]
            ax.plot(xs, ys, color=pal[i], lw=2, label=p.replace("_", " "))
        ax.set_title(f"{title}: cumulative share of enacted moral initiations", fontsize=10.5,
                     color="#2b2b29", loc="left")
        ax.set_xlabel("canto", fontsize=9, color="#6b6a63")
        ax.set_xlim(1, 30)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.yaxis.grid(True, color="#e4e3dd")
        ax.tick_params(colors="#6b6a63", labelsize=8)
        for b in (8.5, 15.5, 23.5):
            ax.axvline(b, color="#e4e3dd", lw=1, ls="--")
        ax.legend(frameon=False, fontsize=8, loc="upper left")
    axes[0].set_ylabel("share of initiations so far", fontsize=9, color="#6b6a63")
    fig.text(0.01, 0.005, "Shown once at least 10 enacted moral initiations have accumulated; "
             "dashed lines mark narrative quarters.", fontsize=8, color="#6b6a63")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path, dpi=170)
    plt.close(fig)


def main():
    lex = load_lexicon()
    evs = load_events(False)
    res = run(evs, lex)
    res["sensitivity_without_embedded_past"] = {ep: v["quarters"] for ep, v in run(evs, lex, True).items()}
    write_json(RESULTS / "comparison" / "canto_trajectories.json", res)
    with open(RESULTS / "comparison" / "canto_series.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["epic", "canto", *VALS])
        for ep in EPICS:
            for s in range(1, 31):
                c = res[ep]["per_canto"][s]
                w.writerow([ep, s] + [c.get(v, 0) for v in VALS])
    (RESULTS / "exploratory_figures").mkdir(exist_ok=True)
    figure(res, RESULTS / "exploratory_figures" / "fig_temporal_trajectories.png")
    for ep in EPICS:
        print(ep)
        for q in res[ep]["quarters"]:
            print("  ", q)


if __name__ == "__main__":
    main()
