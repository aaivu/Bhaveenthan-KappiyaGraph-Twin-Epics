"""E10: linguistic and rhetorical comparison, to check whether the agency differences
line up with stylistic ones.

Every measure is size-controlled: either a per-10,000-character rate, or a mean over random
5,000-token windows (500 draws). Intervals are section-block bootstraps (1,000 draws).
Text: VERSE + PROSE + POST_VENBA lines of cantos 1-30 (prefaces/epilogues excluded).

Measures
  lexical   MATTR (window 500), hapax share per 5k-token window, chars/token, tokens/line.
            These are reported but NOT compared, because the two e-texts tokenise differently
            (SIL keeps sandhi-fused words; MAN splits them)
  discourse quotative markers (என்று / என / எனா / எனும்) per 1k tokens
            vocatives (word-final -ஓய் / -ஆய் / -ஈர் / -மின் or a following "!") per 1k tokens
            interrogatives (யாது / யார் / எவன் / யாங்கு / என்னை / word-final -ஓ?) per 1k tokens
            imperatives/exhortatives (-மின் / -உமின் / -ஆய் + கேள் / -க) per 1k tokens
            negation (-இலர் / -இலன் / -அல்ல / இல்லை / -ஆது / -ஆமல்) per 1k tokens
  graph-linked  share of curated-event evidence lines in SPEECH_ACT vs NARRATED vs DOCTRINAL events

All markers are surface heuristics for comparison between the two texts, not a
morphological analysis. They are listed in MARKERS so they can be audited.
Outputs: results/comparison/style_markers.json, results/exploratory_figures/fig_style.png
"""
from __future__ import annotations

import collections
import json
import random
import re

from .data import lines_by_uid, load_curated, load_lines, write_json
from .paths import RESULTS

SEED = 20261022
EPICS = ["silappatikaram", "manimekalai"]
TOK = re.compile(r"[஀-௿]+")
# Edition-robust markers. The SIL e-text keeps words fused by sandhi, while the MAN e-text
# splits them and adds editorial quotation marks and "!". So every marker is an
# UNANCHORED substring counted per 10,000 Tamil characters, and punctuation is never
# used as a marker.
MARKERS = {
    "quotative": re.compile(r"என்று|என(?=[க்ச்த்ப்வா]|\s|$)|எனும்|என்ற(?:னள்|னன்|லும்|ாள்|ான்|னர்)"),
    "vocative": re.compile(r"ோய்(?![\u0B80-\u0BFF])|ீர்(?![\u0B80-\u0BFF])|ாய்!?(?=\s|$)"),
    "interrogative": re.compile(r"யாது|யார்|எவன்|யாங்கு|என்னை|எவர்|எவ்வாறு"),
    "imperative": re.compile(r"மின்(?![\u0B80-\u0BFF])|கேளாய்|கேண்மின்|கேள்"),
    "negation": re.compile(r"இலர்|இலன்|இலள்|ிலர்|ிலன்|ிலள்|அல்ல|இல்லை|ாமல்|ிலேன்|ிலை(?![\u0B80-\u0BFF])"),
}
CHAR = re.compile(r"[\u0B80-\u0BFF]")


def load_text():
    lines = load_lines(("VERSE", "PROSE", "POST_VENBA"))
    lines = [line for line in lines if line["section_no"]]
    return lines


def mattr(tokens, w=500):
    if len(tokens) < w:
        return len(set(tokens)) / max(1, len(tokens))
    c = collections.Counter(tokens[:w])
    tot = len(c) / w
    n = 1
    for i in range(w, len(tokens)):
        c[tokens[i]] += 1
        old = tokens[i - w]
        c[old] -= 1
        if c[old] == 0:
            del c[old]
        tot += len(c) / w
        n += 1
    return tot / n


def measures(lines, rng):
    toks = [t for line in lines for t in TOK.findall(line["text"])]
    n = len(toks)
    if n == 0:
        return None
    out = {"tokens": n, "lines": len(lines),
           "tokens_per_line": n / len(lines),
           "chars_per_token": sum(len(t) for t in toks) / n,
           "mattr500": mattr(toks)}
    text = "\n".join(line["text"] for line in lines)
    nch = len(CHAR.findall(text))
    out["tamil_chars"] = nch
    for k, rx in MARKERS.items():
        out[f"{k}_per_10k_chars"] = 10000 * len(rx.findall(text)) / nch
    if n >= 5000:
        hs = []
        for _ in range(50):
            st = rng.randrange(0, n - 5000 + 1)
            win = toks[st:st + 5000]
            c = collections.Counter(win)
            hs.append(sum(1 for v in c.values() if v == 1) / 5000)
        out["hapax_share_5k"] = sum(hs) / len(hs)
    return out


def bootstrap(lines, key, n=1000, seed=SEED):
    rng = random.Random(seed)
    blocks = collections.defaultdict(list)
    for line in lines:
        blocks[line["section_no"]].append(line)
    B = list(blocks.values())
    vals = []
    for _ in range(n):
        samp = [line for _ in B for line in rng.choice(B)]
        toks = [t for line in samp for t in TOK.findall(line["text"])]
        if key.endswith("_per_10k_chars"):
            text = "\n".join(line["text"] for line in samp)
            vals.append(10000 * len(MARKERS[key.replace("_per_10k_chars", "")].findall(text)) / len(CHAR.findall(text)))
        elif key == "tokens_per_line":
            vals.append(len(toks) / len(samp))
        elif key == "chars_per_token":
            vals.append(sum(len(t) for t in toks) / len(toks))

    vals.sort()
    return [round(vals[int(0.025 * n)], 3), round(vals[int(0.975 * n) - 1], 3)]


def graph_linked():
    by = lines_by_uid()
    out = {}
    for ep in EPICS:
        status_lines = collections.defaultdict(set)
        for e in load_curated():
            if e["epic"] != ep or e["section_no"] < 1:
                continue
            for u in e["evidence"]:
                status_lines[e["narrative_status"]].add(u)
        allu = set().union(*status_lines.values())
        out[ep] = {s: round(len(v) / len(allu), 3) for s, v in sorted(status_lines.items())}
        out[ep]["evidence_lines"] = len(allu)
        tot = sum(1 for u, line in by.items() if line["epic"] == ep and line["section_no"] and
                  line["block_type"] in ("VERSE", "PROSE", "POST_VENBA"))
        out[ep]["coverage_of_text_lines"] = round(len(allu) / tot, 3)
    return out


def figure(res, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    keys = ["quotative_per_10k_chars", "vocative_per_10k_chars", "interrogative_per_10k_chars",
            "imperative_per_10k_chars", "negation_per_10k_chars"]
    C = {"silappatikaram": "#2a78d6", "manimekalai": "#eb6834"}
    N = {"silappatikaram": "Silappatikāram", "manimekalai": "Maṇimēkalai"}
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for j, ep in enumerate(EPICS):
        xs = [i + (j - 0.5) * 0.36 for i in range(len(keys))]
        ys = [res[ep]["point"][k] for k in keys]
        ci = [res[ep]["ci95"][k] for k in keys]
        ax.bar(xs, ys, width=0.34, color=C[ep], label=N[ep], edgecolor="white", linewidth=2)
        err = [[y - c[0] for y, c in zip(ys, ci, strict=True)], [c[1] - y for y, c in zip(ys, ci, strict=True)]]
        ax.errorbar(xs, ys, yerr=err, fmt="none", ecolor="#2b2b29", elinewidth=1, capsize=3)
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels([k.replace("_per_10k_chars", "") for k in keys], fontsize=9, color="#6b6a63")
    ax.set_ylabel("markers per 10,000 Tamil characters", fontsize=9, color="#6b6a63")
    ax.set_title("Discourse markers (surface heuristics), 95% canto-block bootstrap", fontsize=10.5,
                 color="#2b2b29", loc="left")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.yaxis.grid(True, color="#e4e3dd")
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


def main():
    rng = random.Random(SEED)
    lines = load_text()
    res = {}
    for ep in EPICS:
        L = [line for line in lines if line["epic"] == ep]
        m = measures(L, rng)
        res[ep] = {"point": {k: round(v, 4) if isinstance(v, float) else v for k, v in m.items()},
                   "ci95": {k: bootstrap(L, k) for k in m if k.endswith("_per_10k_chars") or k in
                            ("tokens_per_line", "chars_per_token")}}
        # doctrinal-free variant for Manimekalai
        if ep == "manimekalai":
            L2 = [line for line in L if line["section_no"] not in (27, 29, 30)]
            m2 = measures(L2, rng)
            res[ep]["without_doctrinal_cantos"] = {k: round(v, 4) if isinstance(v, float) else v for k, v in m2.items()}
    res["graph_linked_evidence_share_by_status"] = graph_linked()
    res["markers"] = {k: v.pattern for k, v in MARKERS.items()}
    res["edition_confound"] = ("Token-based measures (tokens_per_line, chars_per_token, mattr500, "
                               "hapax_share_5k) are NOT comparable across the two epics: the SIL e-text "
                               "fuses words by sandhi (7.5 chars/token) while the MAN e-text splits them "
                               "(5.9). Only the per-character marker rates are compared.")
    res["note"] = ("Surface heuristics on unsegmented Old Tamil; sandhi and bound morphemes make these "
                   "approximate. Use them for comparisons between the two texts only.")
    write_json(RESULTS / "comparison" / "style_markers.json", res)
    figure(res, RESULTS / "exploratory_figures" / "fig_style.png")
    for ep in EPICS:
        print(ep, res[ep]["point"])
        print("   ci", res[ep]["ci95"])
    print(res["manimekalai"]["without_doctrinal_cantos"])
    print(json.dumps(res["graph_linked_evidence_share_by_status"]))


if __name__ == "__main__":
    main()
