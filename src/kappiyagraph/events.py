"""E4 (actions and roles) and E5 (action vs speech, belief, hypothetical, narrated).

E4. A cue lexicon of Tamil stems per action class (lexicon/actions.json) is matched line
by line. A hit is correct if a curated event of the same class cites that line
(relaxed, class-level match; GUIDELINES.md 5.2). Recall is the share of curated events
whose class fires on at least one of their evidence lines.

E5. Each curated event span gets a narrative status from discourse cues. The first
matching rule wins, in the ontology's precedence order:
DOCTRINAL > PROPHECY > HYPOTHETICAL > BELIEF > EMBEDDED_PAST > REPORTED > SPEECH_ACT,
and NARRATED_EVENT is the default. MAN 27, 29 and 30 are doctrinal cantos.

Writes lexicon/actions.json, data/processed/events_rule.jsonl,
results/extraction/rule_events.json and results/extraction/rule_status_attribution.json.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict

from .data import load_curated, load_lines, write_json, write_jsonl
from .paths import LEXICON, PROCESSED, RESULTS
from .schema import STATUSES

B = r"(?<![\u0B80-\u0BFF])"
DETECT_BLOCKS = ("VERSE", "PROSE", "POST_VENBA")
ACTUAL = {"NARRATED_EVENT", "REPORTED_EVENT", "EMBEDDED_PAST"}

ACTIONS = {
    "FEED": [r"ஊண்", r"உண்டி", r"பசி\s*(தீர்|களை|நீக்|ப்\s*பிணி)", r"அமுது\s*(இட|அளி|ஊட்|சுர)", r"ஐயம்\s*இட", r"ஆருயிர்\s*மருந்து", r"உணவு"],
    "GIVE_ALMS": [r"பிச்சை", r"தானம்", r"ஈத்து", r"ஈந்த", r"இரவலர்க்கு", r"ஐயம்\s*(கொ|ஏற்)"],
    "PROTECT": [r"காத்", r"காப்ப", r"காவல்\s*(செய்|பூண்)", r"புரந்", r"ஓம்ப", r"அருளி"],
    "CONSOLE": [r"தேற்றி", r"தேற்ற", r"அழியல்", r"வருந்தல்", r"இரங்கல்\s*வேண்டா", r"கவல்\s*கெடு"],
    "HEAL": [r"பிணி\s*(தீர்|நீங்)", r"நோய்\s*(தீர்|நீங்)", r"மருந்"],
    "GIVE": [r"கொடுத்", r"அளித்", r"நல்கி", r"ஈந்தன", r"தந்தன", r"கொள்க\s*என"],
    "RESCUE_RELEASE": [r"சிறை\s*(நீக்|வீடு|விடு)", r"விடுவித்", r"விடுத்தன", r"எடுத்த(னள|னன|து)"],
    "KILL": [r"கொன்", r"கொல்(?!\s*என)", r"கொலை", r"உயிர்\s*(நீக்|போக்|உண்)", r"வாளின்\s*வீழ்", r"துணித்", r"கூற்று"],
    "WOUND_STRIKE": [r"எறிந்", r"எற்றி", r"புடைத்", r"வெட்டி", r"அடித்"],
    "DECEIVE": [r"வஞ்ச(ம|கம|னை)", r"பொய்(?!ம்மை)", r"மாயம்\s*செய்", r"கரந்"],
    "FALSE_ACCUSE": [r"கள்வன்", r"கள்வ(ன|னை)", r"பழி\s*(சுமத்|உரை)", r"ஒற்றன்"],
    "DESTROY_BURN": [r"எரி(த்|ய|க)", r"அழல்", r"தீ\s*(மடு|ஊட்|இட)", r"சிதை", r"கடல்\s*(கொள|வயிறு\s*புக)"],
    "IMPRISON": [r"சிறை(?!\s*(நீக்|வீடு|விடு))", r"சிறைக்\s*கோட்ட", r"அடைப்ப", r"அடைத்"],
    "ABANDON": [r"நீத்", r"கைவிட்", r"துறந்(?!த\s*அற)", r"பிரிந்"],
    "CURSE": [r"சாபம்", r"சபித்"],
    "WAR_CONQUER": [r"வென்", r"வெற்றி", r"போர்", r"செரு", r"அமர்க்கள", r"படை\s*(எழு|கொண்)"],
    "JUDGE": [r"முறை\s*(செய்|பிழை|கேட்)", r"செங்கோல்", r"கொடுங்கோல்", r"வழக்கு"],
    "PUNISH": [r"தண்டி", r"ஒறுத்", r"ஒறுப்"],
    "CHALLENGE_VERDICT": [r"தேரா\s*மன்னா", r"தேராய்", r"முறை\s*அன்று", r"இசையாது"],
    "PROVE_TESTIFY": [r"சான்று", r"காட்டி(னள|னன|ன)", r"உடைத்(தனள|தாள்)", r"மெய்\s*என"],
    "ACKNOWLEDGE_WRONG": [r"யானே\s*கள்வன்", r"பிழைத்தேன்", r"தவறு", r"பொறுக்க", r"சிறுமை\s*செய்தேன்"],
    "RETRIBUTION": [r"வினைப்\s*பயன்", r"ஊழ்\s*வினை", r"வல்\s*வினை", r"உம்மை\s*வினை", r"உருத்து"],
    "FORGIVE": [r"பொறுத்", r"எதிர்\s*வணங்"],
    "TRANSFORM_INSTITUTION": [r"அறக்கோட்டம்\s*ஆக்", r"ஆக்கினன்", r"அறவோர்க்கு\s*ஆக்"],
    "ESTABLISH": [r"கோட்டம்\s*(சமை|இயற்ற|அமை)", r"கோயில்", r"கடவுள்\s*மங்கல", r"சயித்த", r"சேதிய", r"நாட்டினன்", r"இயற்றிய"],
    "REQUEST_REFORM": [r"சிறைக்\s*கோட்டம்\s*அறக்", r"அருளறம்\s*பூண்"],
    "CONVERT": [r"சரண்", r"சரணாகதி", r"மும்மணி"],
    "SPEAK": [r"உரைத்", r"உரைப்ப", r"கூறி", r"கூறின", r"சொல்லி", r"மொழிந்", r"இயம்பி", r"என்றனள்", r"என்றனன்", r"எனக்\s*கூற"],
    "COMMAND": [r"ஏவ", r"பணித்", r"அருளினன்", r"என்று\s*ஏவ"],
    "REQUEST": [r"வேண்டி", r"இரந்", r"தருக", r"அருளல்\s*வேண்டு", r"வேண்டும்\s*என"],
    "LAMENT": [r"அழுது", r"அழுத", r"அரற்றி", r"புலம்பி", r"ஏங்கி", r"கலுழ்", r"கண்ணீர்"],
    "VOW": [r"சூள்", r"வஞ்சினம்", r"செய்குவல்", r"செய்கேன்", r"ஆகுக\s*என"],
    "TEACH": [r"அறம்\s*(உரை|கூறு|பகர்)", r"அறம்\s*கேட்", r"உணர்த்தி", r"ஓதி", r"கேளாய்", r"கேண்மின்"],
    "DEBATE_QUESTION": [r"யாது\s*என", r"யார்\s*என", r"என்\s*என", r"வினவ", r"உரைமினோ"],
    "WORSHIP": [r"தொழு", r"வணங்", r"ஏத்தி", r"இறைஞ்ச", r"வலம்\s*(கொண்|செய்)", r"பணிந்"],
    "RENOUNCE": [r"துறவி", r"துறந்", r"தவம்\s*(புரி|பூண்|தாங்)", r"மாதவர்\s*பள்ளி"],
    "MARRY": [r"மணம்", r"மணவணி", r"வதுவை", r"மணந்"],
    "SEPARATE": [r"பிரிவு", r"பிரிந்"],
    "REUNITE": [r"கூடின", r"சேர்ந்தன", r"கண்டனர்"],
    "PURSUE_ROMANTICALLY": [r"காமம்", r"காதல்", r"வேட்கை"],
    "ACCOMPANY": [r"உடன்\s*(சென்|போ|வந்)", r"தன்னொடு\s*(சென்|போ)"],
    "PERFORM_ART": [r"ஆடின", r"ஆடல்", r"பாடி", r"பாடல்", r"யாழ்", r"நாடக", r"கூத்"],
    "TRAVEL": [r"சென்ற", r"சென்று", r"போயின", r"புக்க", r"புகுந்", r"எய்தி", r"அடைந்", r"இழிந்", r"பறந்"],
    "PERCEIVE_LEARN": [r"கண்டு", r"கேட்டு", r"அறிந்", r"உணர்ந்"],
    "BELIEF": [r"என\s*நினை", r"எண்ணி", r"அஞ்சி", r"ஐயுற்"],
    "DIVINE_INTERVENTION": [r"தெய்வம்\s*(தோன்|வந்)", r"விசும்பில்", r"வானவர்"],
    "DIE": [r"இறந்", r"மாய்ந்", r"விளிந்", r"மடிந்", r"உயிர்\s*நீத்", r"சாதல்", r"பொன்றின"],
    "REBIRTH_RECOGNITION": [r"பிறப்பு\s*உணர்", r"பிறப்பினை\s*உணர்", r"முற்பிறப்பு", r"மறு\s*பிறப்பு"],
    "ABDUCT": [r"எடுத்துக்\s*கொண்", r"கவர்ந்"],
}

DOCTRINAL_CANTOS = {("manimekalai", 27), ("manimekalai", 29), ("manimekalai", 30)}

CUES = {
    "DOCTRINAL": [r"என்பது\s*யாது", r"எனப்படுவது", r"எனப்\s*படும்", r"வேண்டும்$", r"கடிமின்", r"ஓம்புமின்", r"போற்றுமின்"],
    "PROPHECY": [r"குவ(ன்|ள்|ர்)", r"குவென்", r"குவம்", r"கணி\s*எடுத்து", r"வரூஉம்", r"தோன்றும்", r"எய்தும்$", r"புகூஉம்", r"ஆகுவ"],
    "HYPOTHETICAL": [r"ஆயின்", r"ஆயினும்", r"எனின்", r"ஆகில்", r"(?<=[஀-௿])இன்\s"],
    "BELIEF": [r"கொல்(?!ல)", r"போலும்", r"என\s*நினை", r"எண்ணி", r"அஞ்சினேன்", r"கருதி"],
    "EMBEDDED_PAST": [r"முன்\s*நாள்", r"பண்டு", r"அந்\s*நாள்", r"முற்பிறப்பு", r"முன்\s*செய்", r"பிறப்பில்", r"ஒரு\s*நாள்"],
    "REPORTED": [r"என்று\s*உரைத்த", r"எனக்\s*கேட்", r"எனக்\s*கேட்டு", r"என்பது\s*கேட்டு", r"உரைத்தனர்"],
    "SPEECH_ACT": [r"!", r"'", r"\"", r"‘", r"’", r"கேளாய்", r"என்றனள்", r"என்றனன்", r"என்று", r"என\s", r"ஆய்$", r"ஓய்", r"மின்$"],
}
ORDER = ["DOCTRINAL", "PROPHECY", "HYPOTHETICAL", "BELIEF", "EMBEDDED_PAST", "REPORTED", "SPEECH_ACT"]


def classify_status(event: dict, text: str) -> str:
    if (event["epic"], event["section_no"]) in DOCTRINAL_CANTOS:
        return "DOCTRINAL"
    for status in ORDER:
        if any(re.search(p, text) for p in CUES[status]):
            return "REPORTED_EVENT" if status == "REPORTED" else status
    return "NARRATED_EVENT"


def detect(lines: list[dict]) -> list[dict]:
    patterns = {c: [re.compile(B + p) for p in ps] for c, ps in ACTIONS.items()}
    return [{"uid": line["uid"], "action_class": c}
            for line in lines if line["block_type"] in DETECT_BLOCKS
            for c, ps in patterns.items() if any(p.search(line["text"]) for p in ps)]


def evaluate_detection(pred: list[dict], events: list[dict]) -> dict:
    gold_on_line = defaultdict(set)
    for ev in events:
        for u in ev["evidence"]:
            gold_on_line[u].add(ev["action_class"])
    pred_on_line = defaultdict(set)
    for p in pred:
        pred_on_line[p["uid"]].add(p["action_class"])

    def found(ev):
        return any(ev["action_class"] in pred_on_line[u] for u in ev["evidence"])

    tp = sum(p["action_class"] in gold_on_line[p["uid"]] for p in pred)
    precision = tp / len(pred) if pred else 0.0
    recall = sum(found(ev) for ev in events) / len(events)
    by_valence = defaultdict(list)
    for ev in events:
        by_valence[ev["moral_valence"]].append(found(ev))
    per_class = {}
    for c in ACTIONS:
        hits = [p for p in pred if p["action_class"] == c]
        gold = [ev for ev in events if ev["action_class"] == c]
        n_tp = sum(c in gold_on_line[p["uid"]] for p in hits)
        per_class[c] = {"pred": len(hits), "precision": round(n_tp / len(hits), 3) if hits else None,
                        "gold": len(gold), "recall": round(sum(map(found, gold)) / len(gold), 3) if gold else None}
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
    return {
        "n_pred_line_events": len(pred), "n_curated_events": len(events),
        "precision_line_relaxed": round(precision, 3), "recall_event_relaxed": round(recall, 3),
        "f1": round(f1, 3),
        "recall_by_valence": {v: round(sum(xs) / len(xs), 3) for v, xs in by_valence.items()},
        "per_class": per_class,
        "note": "Class-level relaxed match against the silver graph. Precision is a lower bound, "
                "because the curated graph does not list every event in the text.",
    }


def evaluate_attribution(events: list[dict], by_uid: dict) -> dict:
    confusion = {g: Counter() for g in STATUSES}
    for ev in events:
        text = " ".join(by_uid[u]["text"] for u in ev["evidence"])
        confusion[ev["narrative_status"]][classify_status(ev, text)] += 1
    n = len(events)
    per_label, f1s = {}, []
    for g in STATUSES:
        support = sum(confusion[g].values())
        tp = confusion[g][g]
        fp = sum(confusion[o][g] for o in STATUSES if o != g)
        p = tp / (tp + fp) if tp + fp else 0
        r = tp / support if support else 0
        f = 2 * p * r / (p + r) if p + r else 0
        per_label[g] = {"n": support, "precision": round(p, 3), "recall": round(r, 3), "f1": round(f, 3)}
        if support:
            f1s.append(f)
    majority = max(STATUSES, key=lambda g: sum(confusion[g].values()))
    binary_ok = sum(k for g in STATUSES for pred, k in confusion[g].items() if (g in ACTUAL) == (pred in ACTUAL))
    return {
        "n": n,
        "accuracy": round(sum(confusion[g][g] for g in STATUSES) / n, 3),
        "macro_f1": round(sum(f1s) / len(f1s), 3),
        "majority_baseline": {"label": majority, "accuracy": round(sum(confusion[majority].values()) / n, 3)},
        "binary_actual_vs_discourse_accuracy": round(binary_ok / n, 3),
        "per_label": per_label,
        "confusion": {g: dict(confusion[g]) for g in STATUSES},
    }


def main():
    (LEXICON / "actions.json").write_text(json.dumps(ACTIONS, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = load_lines()
    events = load_curated()
    pred = detect(lines)
    write_jsonl(PROCESSED / "events_rule.jsonl", pred)
    e4 = evaluate_detection(pred, events)
    e5 = evaluate_attribution(events, {line["uid"]: line for line in lines})
    write_json(RESULTS / "extraction" / "rule_events.json", e4)
    write_json(RESULTS / "extraction" / "rule_status_attribution.json", e5)
    print(f"E4 P={e4['precision_line_relaxed']} R={e4['recall_event_relaxed']} F1={e4['f1']}")
    print(f"E5 acc={e5['accuracy']} macro-F1={e5['macro_f1']} majority={e5['majority_baseline']}")


if __name__ == "__main__":
    main()
