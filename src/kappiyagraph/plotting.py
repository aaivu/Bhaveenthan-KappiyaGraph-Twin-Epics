"""Shared plotting style and helpers for the figures.

Figures are drawn at their printed size (16 cm text width) and saved to figures/ as a
vector PDF and a 600-dpi PNG. Categories use the Okabe-Ito colour-blind-safe palette; the two
epics are never colour-coded.
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path  # noqa: E402

from .graphs import INSTITUTIONS, expand  # noqa: E402
from .paths import ROOT  # noqa: E402
from .schema import VALENCES, is_enacted  # noqa: E402

OUT = ROOT / "figures"
CM = 1 / 2.54
FULL, COL = 16.0 * CM, 8.0 * CM

# Okabe-Ito colour-blind-safe palette for the four categories; epics are never colour-coded
VAL_COLOR = {"CARE": "#009E73", "HARM": "#D55E00", "JUSTICE": "#0072B2", "REFORM": "#CC79A7"}
EPIC_COLOR = {"silappatikaram": "#3b3a36", "manimekalai": "#3b3a36"}
EPIC_NAME = {"silappatikaram": "Cilappatikāram", "manimekalai": "Maṇimēkalai"}
INK, MUTED, GRID, SURFACE = "#2b2b29", "#6b6a63", "#e4e3dd", "#ffffff"
COMMUNITY_TINTS = ["#dbe8f7", "#fde3d6", "#d6f0e5", "#fbe9c2", "#f6dce7", "#e6e3f3"]

SHORT = {
    "pandiyan": "Pāṇṭiya king", "aputtiran": "Āputtiraṉ", "kavunti": "Kavunti",
    "aravana_adigal": "Aṟavaṇa Aṭikaḷ", "manimekala_deity": "goddess Maṇimēkalā",
    "hungry_poor": "the hungry", "all_beings": "all beings", "kanaka_vijaya": "Kaṉakaṉ & Vijayaṉ",
    "puhar": "Pukār", "eyinar": "Eyiṉar hunters", "aryan_kings": "Aryan kings",
    "kanaka": "Kaṉakaṉ", "vijaya": "Vijayaṉ", "chola_king": "Chola king",
    "parattai": "the mocking pair", "parattai_companion": "his companion", "vanacarini": "forest goddess",
    "urvasi": "Urvaśī", "karikalan": "Karikālaṉ", "imayam": "the Himalaya",
    "velliday_manram": "Veḷḷiṭai maṉṟam", "ilanci_manram": "Ilañci maṉṟam",
    "nedunkal_manram": "Neṭuṅkal maṉṟam", "pavai_manram": "Pāvai maṉṟam", "musukundan": "Mucukuntaṉ",
    "nala": "Naḷaṉ", "damayanti": "Tamayanti", "sayalan_wife": "Cāyalaṉ's wife", "aiyai_madari": "Aiyai",
    "madurai_citizens": "Madurai citizens", "madurai_women": "Madurai women", "suryan": "the Sun",
    "sibi": "Cibi", "manuneethi_cholan": "Maṉunīti Cōḻaṉ", "manuneethi_son": "his son",
    "chaste_wife_puhar": "a chaste wife of Pukār", "co_wife_child": "co-wife's child",
    "four_bhutas": "four Bhūtas", "parasaran": "Parācaraṉ", "neeli": "Nīli",
    "singapura_king": "king of Ciṅkapuram", "northern_brahmins": "northern Brahmins",
    "chera_warriors": "Chera warriors", "nurruvar_kannar": "Nūṟṟuvar Kaṉṉar", "manaykan": "Māṉāykaṉ",
    "kayavaku": "Kayavāku", "yazh": "the yāḻ", "bhuta_vadi": "Bhūtavādi", "vedic_schools": "Vedic schools",
    "three_jewels": "the Three Jewels", "marutavegan": "Marutavēkaṉ", "jain_monks": "Jain monks",
    "attipati": "Attipati", "idavayam": "Iṭavayam", "idavayam_citizens": "people of Iṭavayam",
    "sali": "Cāli", "ilambuti": "Iḷampūti", "merchants_nine": "nine merchants", "savaka_king": "Cāvaka king",
    "viruchika_sage": "sage Viruccikaṉ", "naga_people": "Nāga people", "chitra_deity": "Citra deity",
    "indra_festival": "Indra festival", "vindha_kadigai": "Vintakaṭikai", "kantan": "Kantaṉ",
    "kakantan_son": "Kākantaṉ's son", "kakantan_son2": "Kākantaṉ's younger son", "vasantavai": "Vacantavai",
    "naga_prince": "Nāga prince", "charana_sages": "Cāraṇa sages", "caitya": "the caitya",
    "replica_manipallavam": "replica Maṇipallavam", "dakshinan": "Takkiṇaṉ", "aravor": "the virtuous",
    "lotus_seat_shrine": "lotus-seat shrine", "brahmin_wife": "Brahmin wife",
    "brahmin_husband": "Brahmin husband", "old_brahmin": "old Brahmin", "brahmin_teacher": "Brahmin teacher",
}

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Liberation Serif", "DejaVu Serif"],
    "font.size": 7.5, "axes.titlesize": 8, "axes.labelsize": 7.5, "xtick.labelsize": 6.5,
    "ytick.labelsize": 6.5, "legend.fontsize": 6.5, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "pdf.fonttype": 42, "ps.fonttype": 42,
    "savefig.facecolor": SURFACE, "figure.facecolor": SURFACE,
})


def name(eid: str, lexicon: dict) -> str:
    if eid in SHORT:
        return SHORT[eid]
    label = (lexicon.get(eid) or {}).get("label") or eid.replace("_", " ")
    return label.split(" (")[0].split(" / ")[0]


def save(fig, stem: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{stem}.pdf", bbox_inches="tight", pad_inches=0.02)
    fig.savefig(OUT / f"{stem}.png", dpi=600, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def dominant_valence(G: nx.MultiDiGraph) -> dict:
    by_pair = defaultdict(Counter)
    for a, b, d in G.edges(data=True):
        by_pair[(a, b)][d["val"]] += 1
    return {p: c.most_common(1)[0][0] for p, c in by_pair.items()}


# ----------------------------------------------------------------------------- Sankey helpers
STATUS_GROUP = {"NARRATED_EVENT": "narrated", "SPEECH_ACT": "speech act", "REPORTED_EVENT": "reported / past",
                "EMBEDDED_PAST": "reported / past", "PROPHECY": "foretold / believed",
                "BELIEF": "foretold / believed", "HYPOTHETICAL": "foretold / believed",
                "METAPHORICAL": "foretold / believed", "DOCTRINAL": "doctrinal"}
STATUS_ORDER = ["narrated", "speech act", "reported / past", "foretold / believed", "doctrinal"]
CLASS_LABEL = {"FEED": "feed", "GIVE_ALMS": "give alms", "PROTECT": "protect", "CONSOLE": "console",
               "HEAL": "heal", "GIVE": "give", "RESCUE_RELEASE": "rescue / release", "KILL": "kill",
               "WOUND_STRIKE": "wound / assault", "DECEIVE": "deceive", "FALSE_ACCUSE": "false accusation",
               "DESTROY_BURN": "destroy / burn", "IMPRISON": "imprison", "ABANDON": "abandon", "CURSE": "curse",
               "WAR_CONQUER": "war / conquest", "ABDUCT": "abduct", "JUDGE": "judge", "PUNISH": "punish",
               "CHALLENGE_VERDICT": "challenge verdict", "PROVE_TESTIFY": "prove / testify",
               "ACKNOWLEDGE_WRONG": "admit wrong", "RETRIBUTION": "retribution", "FORGIVE": "forgive",
               "TRANSFORM_INSTITUTION": "transform institution", "ESTABLISH": "found / establish",
               "REQUEST_REFORM": "request reform", "CONVERT": "convert"}


def flow_records(events, lexicon, ep, k_actor=6, k_class=8, k_recipient=6):
    rows = []
    for e in events:
        if e["epic"] != ep or e["moral_valence"] == "NONE":
            continue
        actor = e["initiator"] or "—"
        recipient = e["beneficiary"] if e["moral_valence"] == "CARE" and e["beneficiary"] else (e["target"] or e["beneficiary"])
        rows.append({"actor": actor, "cls": e["action_class"], "recipient": recipient or "none stated",
                     "status": STATUS_GROUP[e["narrative_status"]], "val": e["moral_valence"]})
    top_a = {a for a, _ in Counter(r["actor"] for r in rows if r["actor"] != "—").most_common(k_actor)}
    top_c = {c for c, _ in Counter(r["cls"] for r in rows).most_common(k_class)}
    top_r = {x for x, _ in Counter(r["recipient"] for r in rows if r["recipient"] != "none stated").most_common(k_recipient)}
    for r in rows:
        r["actor"] = name(r["actor"], lexicon) if r["actor"] in top_a else "other characters"
        r["cls"] = CLASS_LABEL[r["cls"]] if r["cls"] in top_c else f"other {r['val'].lower()}"
        r["recipient"] = name(r["recipient"], lexicon) if r["recipient"] in top_r else (
            "none stated" if r["recipient"] == "none stated" else "other recipients")
    return rows


def draw_sankey(ax, rows, title):
    stages = ["actor", "cls", "recipient", "status"]
    headers = ["Who acts", "Action", "Acted upon / for", "Narrative status"]
    total = len(rows)
    gap = 0.03 * total
    xs = [0.0, 1.0, 2.0, 3.0]
    node_w = 0.07

    def node_order(stage):
        c = Counter(r[stage] for r in rows)
        if stage == "status":
            return [s for s in STATUS_ORDER if s in c]
        if stage == "cls":
            val_of = {}
            for r in rows:
                val_of.setdefault(r["cls"], r["val"])
            return sorted(c, key=lambda k: (VALENCES.index(val_of[k]), k.startswith("other"), -c[k]))
        tail = [k for k in ("other characters", "other recipients", "none stated") if k in c]
        return [k for k, _ in c.most_common() if k not in tail] + tail

    layout = {}
    for s in stages:
        order = node_order(s)
        counts = Counter(r[s] for r in rows)
        span = total + gap * (len(order) - 1)
        y = span
        for k in order:
            h = counts[k]
            layout[(s, k)] = [y - h, y, h]   # bottom, top, count
            y -= h + gap
    out_cursor = {key: v[1] for key, v in layout.items()}
    in_cursor = {key: v[1] for key, v in layout.items()}

    for i in range(3):
        s, t = stages[i], stages[i + 1]
        flows = Counter((r[s], r[t], r["val"]) for r in rows)
        src_order = node_order(s)
        tgt_order = node_order(t)
        for (a, b, v), f in sorted(flows.items(), key=lambda kv: (src_order.index(kv[0][0]),
                                                                  tgt_order.index(kv[0][1]),
                                                                  VALENCES.index(kv[0][2]))):
            y0 = out_cursor[(s, a)]
            out_cursor[(s, a)] -= f
            y1 = in_cursor[(t, b)]
            in_cursor[(t, b)] -= f
            x0, x1 = xs[i] + node_w / 2, xs[i + 1] - node_w / 2
            xm = (x0 + x1) / 2
            verts = [(x0, y0), (xm, y0), (xm, y1), (x1, y1), (x1, y1 - f), (xm, y1 - f), (xm, y0 - f),
                     (x0, y0 - f), (x0, y0)]
            codes = [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.LINETO, Path.CURVE4,
                     Path.CURVE4, Path.CURVE4, Path.CLOSEPOLY]
            ax.add_patch(PathPatch(Path(verts, codes), fc=VAL_COLOR[v], ec="none", alpha=0.42, zorder=1))

    label_h = 0.042 * total   # vertical room one 6.5 pt label needs, in data units
    for s in stages:
        x = xs[stages.index(s)]
        keys = node_order(s)
        want = [(layout[(s, k)][0] + layout[(s, k)][1]) / 2 for k in keys]
        placed = spread(want, label_h)
        for k, y_label, y_node in zip(keys, placed, want, strict=True):
            lo, hi, n = layout[(s, k)]
            ax.add_patch(Rectangle((x - node_w / 2, lo), node_w, hi - lo, fc=INK, ec="none", zorder=2))
            left = s == "actor"
            dx = -0.07 if left else 0.07
            text = f"{n}  {k}" if left else f"{k}  {n}"
            ax.text(x + dx, y_label, text, ha="right" if left else "left", va="center", fontsize=6.5,
                    color=INK, zorder=4,
                    bbox=None if left or s == "status" else dict(boxstyle="round,pad=0.12", fc="white", ec="none",
                                                                  alpha=0.82))
            if abs(y_label - y_node) > 0.25 * label_h:
                ax.plot([x + np.sign(dx) * node_w / 2, x + dx * 0.85], [y_node, y_label], color=MUTED, lw=0.4,
                        zorder=3)
    top = max(v[1] for v in layout.values())
    for x, h in zip(xs, headers, strict=True):
        ax.text(x, top + 0.06 * total, h, ha="center", va="bottom", fontsize=7, color=MUTED, weight="bold")
    ax.set_xlim(-0.85, 3.95)
    ax.set_ylim(-0.04 * total, top + 0.12 * total)
    if title:
        ax.set_title(title, loc="left", fontsize=8.5, color=INK, style="italic", pad=4)
    ax.axis("off")


def spread(want: list[float], d: float) -> list[float]:
    """Move label positions (given top to bottom) apart until neighbours are at least d apart."""
    y = list(want)
    for _ in range(200):
        moved = False
        for i in range(len(y) - 1):
            overlap = d - (y[i] - y[i + 1])
            if overlap > 1e-9:
                y[i] += overlap / 2
                y[i + 1] -= overlap / 2
                moved = True
        if not moved:
            break
    return y


KANDAMS = [(1, 10, "Pukār"), (11, 23, "Maturai"), (24, 30, "Vañci")]
# ----------------------------------------------------------------------------- trajectory helpers
PANELS = {
    "silappatikaram": [("kovalan", "Kōvalaṉ"), ("kannaki", "Kaṇṇaki"), ("pandiyan", "Pāṇṭiya king"),
                       ("chenguttuvan", "Ceṅkuṭṭuvaṉ"), ("__inst__", "Institutions & reform")],
    "manimekalai": [("manimekalai", "Maṇimēkalai"), ("udayakumaran", "Udayakumāraṉ"),
                    ("rajamadevi", "Rājamātēvi"), ("aputtiran", "Āputtiraṉ"),
                    ("__inst__", "Institutions & reform")],
}


def institutional(e, lexicon) -> bool:
    t = e["target"]
    return e["moral_valence"] == "REFORM" or (t in INSTITUTIONS or (lexicon.get(t) or {}).get("type") == "INSTITUTION")


def trajectory(events, lexicon, ep, actor, half=2, n_boot=1000, min_n=8, seed=11):
    rng = random.Random(seed)
    pool = [e for e in events if e["epic"] == ep and is_enacted(e) and e["moral_valence"] != "NONE"]
    xs, mid, lo, hi = [], [], [], []
    for s in range(1, 31):
        window = [e for e in pool if abs(e["section_no"] - s) <= half]
        if len(window) < min_n:
            continue
        if actor == "__inst__":
            hits = [institutional(e, lexicon) for e in window]
        else:
            hits = [actor in expand(e["initiator"], lexicon) for e in window]
        p = sum(hits) / len(hits)
        boots = sorted(sum(rng.choice(hits) for _ in hits) / len(hits) for _ in range(n_boot))
        xs.append(s)
        mid.append(p)
        lo.append(boots[int(0.025 * n_boot)])
        hi.append(boots[int(0.975 * n_boot) - 1])
    return np.array(xs), np.array(mid), np.array(lo), np.array(hi)
