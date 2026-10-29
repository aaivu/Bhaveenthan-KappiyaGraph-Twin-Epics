"""Result figures of the paper, drawn at their printed width (16 cm) so that every label is at
least 7 pt. Categories use the Okabe-Ito colour-blind-safe palette with a second channel
(hatching or marker shape); the two epics are never colour-coded.

  enacted_vs_discussed    (a) enacted and discussed moral records per category and epic;
                          (b) the twelve SIL - MAN differences, the three discussed ones on top
  robustness_checks       justice and care differences under every robustness condition
  canto_heatmap           share of each canto's records by category (kāṇṭam lines after cantos 10, 23)
  initiator_trajectories  each main character's share of initiations (five-canto window)
  moral_flows_*           Sankey diagrams for the appendix, enacted / discussed statuses marked

    PYTHONPATH=src python -m kappiyagraph.figure_results
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

from .graphs import load_events  # noqa: E402
from .ner import load_lexicon  # noqa: E402
from .paths import RESULTS  # noqa: E402
from .plotting import (  # noqa: E402
    CM,
    EPIC_NAME,
    INK,
    MUTED,
    PANELS,
    VAL_COLOR,
    draw_sankey,
    flow_records,
    save,
    trajectory,
)
from .schema import EPICS, is_enacted  # noqa: E402

W = 16.0 * CM
FS = 7.5
GRID = "#dedcd5"
CATS = [("CARE", "Care"), ("HARM", "Harm"), ("JUSTICE", "Justice"), ("REFORM", "Reform")]
plt.rcParams.update(
    {
        "font.family": "serif",
        "font.serif": ["Liberation Serif", "DejaVu Serif"],
        "font.size": FS,
        "axes.titlesize": 8.5,
        "axes.labelsize": FS,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 7,
        "axes.edgecolor": "#9b9a93",
        "axes.linewidth": 0.6,
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.labelcolor": INK,
    }
)
R = lambda f: json.loads((RESULTS / f).read_text(encoding="utf-8"))  # noqa: E731


def light(hex_color: str, t: float = 0.55) -> str:
    c = [int(hex_color[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (255 - x) * t):02x}" for x in c)


# ----------------------------------------------------------------------------- headline
def enacted_vs_discussed():
    c13 = R("comparison/count_reconciliation.json")["counts"]
    fam = {r["test"]: r for r in R("comparison/sensitivity_checks.json")["family"]["rows"]}
    fig = plt.figure(figsize=(W, 8.2 * CM))
    ax = fig.add_axes([0.115, 0.14, 0.30, 0.76])
    y, ticks, labels = 0, [], []
    for cat, label in CATS:
        for ep in EPICS:
            tot = c13[ep]["moral_by_category"][cat]
            en = c13[ep]["enacted_moral_by_category"][cat]
            di = tot - en
            ax.barh(y, en, color=VAL_COLOR[cat], height=0.72, lw=0)
            ax.barh(y, di, left=en, color=light(VAL_COLOR[cat]), height=0.72, hatch="////", edgecolor="white", lw=0)
            ax.text(tot + 1.5, y, f"{di}/{tot} = {100 * di / tot:.0f}%", va="center", fontsize=7, color=INK)
            ticks.append(y)
            labels.append(f"{label}, {'SIL' if ep == EPICS[0] else 'MAN'}")
            y += 1
        y += 0.6
    ax.set_yticks(ticks)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 128)
    ax.set_xlabel("moral records (cantos 1–30)")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.text(0.005, 0.975, "(a) Enacted and discussed moral records", fontsize=8.5, va="top")
    handles = [
        Patch(fc="#7a7a7a", label="enacted"),
        Patch(fc=light("#7a7a7a"), hatch="////", ec="white", label="discussed\n(label: discussed / all)"),
    ]
    ax.legend(handles=handles, loc="lower right", frameon=False, handlelength=1.4, borderaxespad=0.2)

    bx = fig.add_axes([0.64, 0.14, 0.31, 0.76])
    key = ["JUSTICE:enacted", "CARE:P(discussed|category)", "JUSTICE:P(discussed|category)"]
    order = key + [k for k in fam if k not in key]
    for i, k in enumerate(order):
        r = fam[k]
        cat, m = k.split(":")
        d, lo, hi = (100 * v for v in (r["diff"], *r["ci95"]))
        col = VAL_COLOR[cat] if k in key else "#8a8983"
        mk = {"CARE": "s", "HARM": "^", "JUSTICE": "o", "REFORM": "D"}[cat]
        bx.plot([lo, hi], [i, i], color=col, lw=1.2 if k in key else 0.8)
        bx.plot(d, i, marker=mk, color=col, ms=5 if k in key else 3.6, mec="white", mew=0.4)
        lab = f"{cat.title()}, " + {"enacted": r"$R_{\mathrm{enacted}}$", "discussed": r"$R_{\mathrm{discussed}}$",
                                    "P(discussed|category)": "P(discussed)"}[m]
        bx.text(
            -41,
            i,
            lab,
            ha="right",
            va="center",
            fontsize=7,
            color=INK if k in key else MUTED,
            fontweight="bold" if k in key else "normal",
        )
        bx.text(
            41,
            i,
            f"{r['p_holm']:.2f}".lstrip("0") if r["p_holm"] < 1 else "1",
            ha="left",
            va="center",
            fontsize=7,
            color=INK if k in key else MUTED,
        )
    bx.axhline(2.5, color=GRID, lw=0.8)
    bx.axvline(0, color=INK, lw=0.7)
    bx.set_xlim(-40, 40)
    bx.set_ylim(len(order) - 0.4, -0.8)
    bx.set_yticks([])
    bx.text(41, -0.95, "Holm p", ha="left", va="bottom", fontsize=7, color=MUTED)
    bx.set_xlabel("percentage points (95% CI)")
    for s in ("top", "right", "left"):
        bx.spines[s].set_visible(False)
    fig.text(0.47, 0.975, "(b) Differences between the epics (SIL − MAN)", fontsize=8.5, va="top")
    save(fig, "enacted_vs_discussed")


# ----------------------------------------------------------------------------- robustness
def robustness_checks():
    rows = R("comparison/sensitivity_checks.json")["robustness"]
    groups = [
        ("Main result", ["main"]),
        (
            "Definition of enacted",
            ["def_main_layer", "def_no_speech_content", "def_narration", "def_speech_discussed", "def_no_attribution"],
        ),
        (
            "Data subsets",
            [
                "data_prefaces",
                "data_no_doctrinal",
                "data_explicit",
                "data_confidence",
                "data_no_disputed",
                "data_drafted",
            ],
        ),
        ("Simulated errors", ["sim_random_omission", "sim_probe_informed_omission"]),
    ]
    by = {r["key"]: r for r in rows}
    fig, ax = plt.subplots(figsize=(W, 8.4 * CM))
    y, yt, yl, bold = 0, [], [], []
    for gname, keys in groups:
        yt.append(y)
        yl.append(gname)
        bold.append(True)
        y += 0.8
        for k in keys:
            r = by[k]
            for cat, off, mk in (("JUSTICE", -0.17, "o"), ("CARE", 0.17, "s")):
                d, (lo, hi) = 100 * r[cat]["diff"], (100 * v for v in r[cat]["ci95"])
                ax.plot([lo, hi], [y + off, y + off], color=VAL_COLOR[cat], lw=1.0)
                ax.plot(d, y + off, marker=mk, color=VAL_COLOR[cat], ms=4.2, mec="white", mew=0.4)
            yt.append(y)
            yl.append(r["label"])
            bold.append(False)
            y += 1
        y += 0.3
    ax.axvline(0, color=INK, lw=0.7)
    ax.set_yticks(yt)
    ax.set_yticklabels(yl)
    for t, b in zip(ax.get_yticklabels(), bold, strict=True):
        if b:
            t.set_fontweight("bold")
    ax.set_ylim(y - 0.2, -0.6)
    ax.set_xlim(-12, 16)
    ax.set_xlabel("SIL − MAN difference in the share of enacted records, percentage points (95% CI)")
    ax.xaxis.grid(True, color=GRID, lw=0.5)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    handles = [
        Line2D([0], [0], color=VAL_COLOR["JUSTICE"], marker="o", lw=1, ms=4, label="justice"),
        Line2D([0], [0], color=VAL_COLOR["CARE"], marker="s", lw=1, ms=4, label="care"),
    ]
    ax.legend(handles=handles, loc="lower right", frameon=False, ncol=2)
    fig.subplots_adjust(left=0.42, right=0.98, top=0.98, bottom=0.12)
    save(fig, "robustness_checks")


# ----------------------------------------------------------------------------- heatmap
HEAT = [
    ("Care", lambda e: e["moral_valence"] == "CARE"),
    ("Harm", lambda e: e["moral_valence"] == "HARM"),
    ("Justice", lambda e: e["moral_valence"] == "JUSTICE"),
    ("Reform", lambda e: e["moral_valence"] == "REFORM"),
    ("Teaching", lambda e: e["action_class"] in ("TEACH", "DEBATE_QUESTION")),
    ("Discussed", lambda e: not is_enacted(e)),
]
RAMP = LinearSegmentedColormap.from_list("r", ["#ffffff", "#d7e3f1", "#97b8db", "#4f86c0", "#1f4e8a", "#0b2a52"])


def canto_heatmap(events):
    fig = plt.figure(figsize=(W, 11.6 * CM))
    gs = fig.add_gridspec(
        1, 5, width_ratios=[6, 1.1, 0.9, 6, 1.1], wspace=0.05, left=0.08, right=0.99, top=0.88, bottom=0.12
    )
    vmax, im = 0.6, None
    for col, ep in ((0, EPICS[0]), (3, EPICS[1])):
        ax, axn = fig.add_subplot(gs[0, col]), fig.add_subplot(gs[0, col + 1])
        mat, tot = np.full((30, len(HEAT)), np.nan), np.zeros(30)
        for s in range(1, 31):
            E = [e for e in events if e["epic"] == ep and e["section_no"] == s]
            tot[s - 1] = len(E)
            if E:
                mat[s - 1] = [sum(rule(e) for e in E) / len(E) for _, rule in HEAT]
        im = ax.imshow(mat, cmap=RAMP, vmin=0, vmax=vmax, aspect="auto", interpolation="nearest")
        for i in range(30):
            for j in range(len(HEAT)):
                if mat[i, j] >= 0.3:
                    ax.text(
                        j,
                        i,
                        f"{mat[i, j]:.2f}".lstrip("0"),
                        ha="center",
                        va="center",
                        fontsize=7,
                        color="white" if mat[i, j] > 0.4 else INK,
                    )
        ax.set_xticks(range(len(HEAT)))
        ax.set_xticklabels([h for h, _ in HEAT], rotation=35, ha="left", rotation_mode="anchor")
        ax.xaxis.tick_top()
        ax.set_yticks(range(0, 30, 2))
        ax.set_yticklabels([str(i) for i in range(1, 31, 2)])
        ax.set_ylabel("canto")
        ax.tick_params(length=0)
        for x in np.arange(-0.5, len(HEAT), 1):
            ax.axvline(x, color="white", lw=1.2)
        for yy in np.arange(-0.5, 30, 1):
            ax.axhline(yy, color="white", lw=0.5)
        ax.axvline(len(HEAT) - 1.5, color=INK, lw=0.8)
        for s in ax.spines.values():
            s.set_visible(False)
        if ep == EPICS[0]:
            for b in (9.5, 22.5):  # after canto 10 (Pukār | Maturai) and after canto 23 (Maturai | Vañci)
                ax.axhline(b, color=INK, lw=1.0)
        else:
            for c in (27, 29, 30):
                ax.plot([-0.95], [c - 1], "D", ms=3.4, color="#a33", clip_on=False)
        ax.set_title(EPIC_NAME[ep], loc="left", style="italic", pad=26)
        axn.barh(range(30), tot, color="#b9b8b0", height=0.72)
        axn.set_ylim(29.5, -0.5)
        axn.set_xlim(0, max(48, tot.max() * 1.04))
        axn.set_yticks([])
        axn.set_xticks([0, 40])
        axn.xaxis.tick_top()
        axn.set_title("records", fontsize=7, pad=12)
        axn.tick_params(length=0)
        for s in axn.spines.values():
            s.set_visible(False)
    cax = fig.add_axes([0.3, 0.05, 0.4, 0.022])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal")
    cb.set_label("share of all records in the canto")
    cb.outline.set_visible(False)
    save(fig, "canto_heatmap")


# ----------------------------------------------------------------------------- trajectories
def initiator_trajectories(events, lexicon):
    fig, axes = plt.subplots(2, 5, figsize=(W, 8.4 * CM), sharex=True, sharey="row")
    agree = []
    for r, ep in enumerate(EPICS):
        for c, (actor, label) in enumerate(PANELS[ep]):
            ax = axes[r, c]
            xs, mid, lo, hi = trajectory(events, lexicon, ep, actor)
            for half in (1, 3):
                xw, mw, _, _ = trajectory(events, lexicon, ep, actor, half=half, n_boot=10)
                common = sorted(set(xs) & set(xw))
                if common:
                    a = {x: m for x, m in zip(xs, mid, strict=True)}
                    b = {x: m for x, m in zip(xw, mw, strict=True)}
                    agree.append(max(abs(a[x] - b[x]) for x in common))
            ax.fill_between(xs, lo, hi, color="#bdbdb6", alpha=0.6, lw=0)
            ax.plot(xs, mid, color=INK, lw=1.3)
            ax.set_title(label, fontsize=7.5, loc="left", pad=2, style="italic" if actor == "__inst__" else "normal")
            ax.set_xlim(1, 30)
            ax.set_xticks([1, 10, 20, 30])
            ax.yaxis.grid(True, color=GRID, lw=0.5)
            ax.set_axisbelow(True)
            for s in ("top", "right"):
                ax.spines[s].set_visible(False)
            if ep == EPICS[0]:
                for b in (10.5, 23.5):
                    ax.axvline(b, color=MUTED, lw=0.7, ls=(0, (2, 2)))
            else:
                for x0, x1 in ((26.5, 27.5), (28.5, 30)):
                    ax.axvspan(x0, x1, color="#cfcfc8", alpha=0.6, lw=0)
            if c == 0:
                ax.set_ylabel(f"{EPIC_NAME[ep]}\nshare of initiations", fontsize=7.5)
            if r == 1:
                ax.set_xlabel("canto")
        axes[r, 0].set_ylim(0, None)
    handles = [
        Line2D([0], [0], color=INK, lw=1.3, label="five-canto window"),
        Patch(fc="#bdbdb6", label="95% bootstrap band"),
        Line2D([0], [0], color=MUTED, lw=0.7, ls=(0, (2, 2)), label="kāṇṭam boundary"),
        Patch(fc="#cfcfc8", label="doctrinal canto"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, 0.0))
    fig.subplots_adjust(left=0.1, right=0.99, top=0.93, bottom=0.2, wspace=0.12, hspace=0.42)
    save(fig, "initiator_trajectories")
    return round(max(agree), 3)


# ----------------------------------------------------------------------------- flows (appendix)
EPIC_FILE = {"sil": "silappatikaram", "man": "manimekalai"}


def moral_flows(events, lexicon):
    handles = [Rectangle((0, 0), 1, 1, fc=c, alpha=0.6, label=v.title()) for v, c in VAL_COLOR.items()]
    for tag, ep in (("sil", EPICS[0]), ("man", EPICS[1])):
        rows = flow_records(events, lexicon, ep)
        fig, ax = plt.subplots(figsize=(W, 11.5 * CM))
        draw_sankey(ax, rows, f"{EPIC_NAME[ep]}  ({len(rows)} moral records)")
        for t in ax.texts:
            if t.get_fontsize() < 7:
                t.set_fontsize(7)
        # mark which narrative statuses count as enacted and which as discussed
        ys = {t.get_text().rsplit("  ", 1)[0]: t.get_position()[1] for t in ax.texts if t.get_position()[0] > 2.9}
        en = [ys[k] for k in ("narrated", "speech act", "reported / past") if k in ys]
        di = [ys[k] for k in ("foretold / believed", "doctrinal") if k in ys]
        for grp, label in ((en, "enacted"), (di, "discussed")):
            if grp:
                x = 3.82
                ax.plot([x, x], [min(grp) - 4, max(grp) + 4], color=INK, lw=0.9, clip_on=False)
                ax.text(
                    x + 0.05,
                    (min(grp) + max(grp)) / 2,
                    label,
                    rotation=90,
                    va="center",
                    ha="left",
                    fontsize=7.5,
                    fontweight="bold",
                    clip_on=False,
                )
        fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.005))
        fig.subplots_adjust(left=0.0, right=0.95, top=0.95, bottom=0.07)
        save(fig, f"moral_flows_{EPIC_FILE[tag]}")


def main():
    lexicon = load_lexicon()
    events = load_events()
    enacted_vs_discussed()
    robustness_checks()
    canto_heatmap(events)
    agree = initiator_trajectories(events, lexicon)
    moral_flows(events, lexicon)
    out = RESULTS / "comparison" / "window_agreement.json"
    out.write_text(json.dumps({"max_abs_diff_3_7_vs_5_canto_window": agree}))
    print("max |3/7-canto - 5-canto| =", agree)


if __name__ == "__main__":
    main()
