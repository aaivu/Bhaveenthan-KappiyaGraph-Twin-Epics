"""E3: resolve titles, epithets, pronouns and zero subjects to event initiators.

Given each curated event's evidence span (not its roles), predict the initiator.
Each resolver adds one idea to the previous one:

  B0  section protagonist: most-mentioned entity in the canto
  B1  recency: nearest lexicon mention at or before the span
  R1  explicit: a name or scoped epithet inside the span, else B1
  R2  agreement: keep candidates whose gender/number fits the finite verb
      (-ஆன்/-அன் masc., -ஆள்/-அள் fem., -ஆர்/-அர் hon./pl., -அது neut.)
  R3  salience: prefer the canto's most frequent of the three nearest candidates;
      a 2nd-person verb goes to the previous speech act's addressee
  R4  continuity: with no compatible mention in the span, carry the previous
      event's predicted initiator forward (Tamil topic continuity)

Gold initiators come from the silver event graph. A group id counts as correct when
it shares a member with the prediction.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from .data import load_curated, load_lines, write_json, write_jsonl
from .ner import compile_lexicon, load_lexicon, tag_line
from .paths import PROCESSED, RESULTS
from .schema import EPIC_CODE

WINDOW = 150  # lines of left context, never crossing a canto boundary
SYSTEMS = ("B0", "B1", "R1", "R2", "R3", "R4")

# Person-number-gender endings, checked on the last words of a line.
PNG_SUFFIXES = [
    ("pl", re.compile(r"(னர்|னார்|ணர்|ிர்|ீர்|ார்|மின்|ுநர்)$")),
    ("f", re.compile(r"(னள்|ணள்|ாள்|ளாள்|இனள்|ினள்)$")),
    ("m", re.compile(r"(னன்|ணன்|ான்|ோன்|ினன்)$")),
    ("n", re.compile(r"(ன்றது|த்தது|ந்தது|ட்டது|ற்றது|ியது|ிற்று|ன்று)$")),
    ("2", re.compile(r"(னை|னாய்|ிலை|ுதி|ாய்)$")),
]


def verb_png(text: str) -> str | None:
    words = re.findall(r"[஀-௿]+", text)
    for word in reversed(words[-3:]):
        for tag, rx in PNG_SUFFIXES:
            if rx.search(word) and (tag != "2" or len(word) > 3):
                return tag
    return None


def compatible(png: str | None, entry: dict | None) -> bool:
    if png is None or entry is None or entry.get("gender") is None:
        return True
    gender = entry["gender"]
    if png == "pl":
        return gender in ("pl", "m", "f")  # the honorific plural is used for single persons
    if png == "n":
        return gender == "n"
    if png in ("m", "f"):
        return gender == png
    return True


def expand(eid: str | None, lexicon: dict) -> set:
    entry = lexicon.get(eid) or {}
    return set(entry.get("members") or []) | {eid}


def correct(pred, gold, lexicon) -> bool:
    if pred is None or gold is None:
        return pred == gold
    return bool(expand(pred, lexicon) & expand(gold, lexicon))


def accuracy(c: Counter):
    return round(c["correct"] / c["n"], 3) if c["n"] else None


def main():
    lexicon = load_lexicon()
    rules = compile_lexicon(lexicon, True)
    lines = load_lines()
    pos = {line["uid"]: i for i, line in enumerate(lines)}
    mentions = [tag_line(line, rules) for line in lines]
    canto_freq = defaultdict(Counter)
    for line, ms in zip(lines, mentions, strict=True):
        for m in ms:
            canto_freq[(line["epic_code"], line["section_no"])][m["entity"]] += 1

    hits = {s: Counter() for s in SYSTEMS}
    by_status = {s: defaultdict(Counter) for s in SYSTEMS}
    by_explicit = {s: defaultdict(Counter) for s in SYSTEMS}
    in_pool = 0
    resolved = []
    prev_pred = prev_addressee = None

    for ev in load_curated():
        gold = ev["initiator"]
        if gold is None:
            continue
        key = (EPIC_CODE[ev["epic"]], ev["section_no"])
        idxs = sorted(pos[u] for u in ev["evidence"])
        lo, hi = idxs[0], idxs[-1]
        inside = [m for i in idxs for m in mentions[i]]
        left = []
        for i in range(hi, max(-1, lo - WINDOW), -1):
            if (lines[i]["epic_code"], lines[i]["section_no"]) != key:
                break
            left += [m["entity"] for m in reversed(mentions[i])]
        png = verb_png(lines[hi]["text"]) or verb_png(" ".join(lines[i]["text"] for i in idxs))
        explicit = any(m["entity"] in expand(gold, lexicon) for m in inside)

        p = {}
        p["B0"] = canto_freq[key].most_common(1)[0][0] if canto_freq[key] else None
        p["B1"] = left[0] if left else p["B0"]
        p["R1"] = inside[0]["entity"] if inside else p["B1"]

        candidates = [m["entity"] for m in inside] + left
        fitting = [c for c in candidates if compatible(png, lexicon.get(c))]
        p["R2"] = fitting[0] if fitting else p["R1"]

        fitting_inside = [m["entity"] for m in inside if compatible(png, lexicon.get(m["entity"]))]
        if png == "2" and prev_addressee:
            p["R3"] = prev_addressee
        elif fitting_inside:
            p["R3"] = fitting_inside[0]
        elif fitting:
            nearest = list(dict.fromkeys(fitting))[:3]
            p["R3"] = max(nearest, key=lambda c, near=nearest, k=key: (canto_freq[k][c], -near.index(c)))
        else:
            p["R3"] = p["R2"]

        if fitting_inside or not prev_pred or png == "2" or not compatible(png, lexicon.get(prev_pred)):
            p["R4"] = p["R3"]
        else:
            p["R4"] = prev_pred
        prev_pred = p["R4"]

        pool = set().union(*(expand(c, lexicon) for c in candidates)) if candidates else set()
        in_pool += bool(expand(gold, lexicon) & pool)
        if ev["narrative_status"] == "SPEECH_ACT" and ev.get("addressee"):
            prev_addressee = ev["addressee"]

        split = "explicit" if explicit else "implicit"
        for s in SYSTEMS:
            ok = correct(p[s], gold, lexicon)
            for bucket in (hits[s], by_status[s][ev["narrative_status"]], by_explicit[s][split]):
                bucket["correct"] += ok
                bucket["n"] += 1
        resolved.append({"event_id": ev["event_id"], "gold_initiator": gold, "verb_png": png,
                         "explicit_in_span": explicit, **{f"pred_{s}": p[s] for s in SYSTEMS}})

    n = hits["R4"]["n"]
    res = {
        "n_events_with_initiator": n,
        "accuracy": {s: accuracy(hits[s]) for s in SYSTEMS},
        "accuracy_explicit_vs_implicit": {
            s: {k: {"acc": accuracy(v), "n": v["n"]} for k, v in by_explicit[s].items()} for s in SYSTEMS},
        "accuracy_by_status_R4": {k: {"acc": accuracy(v), "n": v["n"]} for k, v in by_status["R4"].items()},
        "oracle_gold_in_candidate_pool": round(in_pool / n, 3),
        "png_distribution": Counter(r["verb_png"] for r in resolved),
        "gold": "data/processed/events_curated.jsonl initiators (silver)",
        "window_lines": WINDOW,
    }
    write_json(RESULTS / "extraction" / "coreference.json", res)
    write_jsonl(PROCESSED / "events_resolved.jsonl", resolved)
    print("accuracy:", res["accuracy"], "oracle:", res["oracle_gold_in_candidate_pool"])


if __name__ == "__main__":
    main()
